from __future__ import annotations
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from uuid import uuid4
from nova.core.db import users, wallets_ledger, pending_ops
from nova.core.money import amount, fmt, fee_for, dec, mongo
from nova.core.wallet import apply_wallet_delta, change_treasury, add_recent_transaction
from nova.core.operations import begin_idempotent, find_idempotent, update_operation, complete_operation, fail_operation, operation_result
from nova.core.logging import transaction_log
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.time import utcnow

async def _push_recent(uid: int, opid: str, entry: dict) -> None:
    marker = f"recent:{opid}"
    await users().update_one(
        {"user_id": int(uid), "nova.recent_transaction_ids": {"$ne": marker}},
        {"$push": {
            "nova.recent_transactions": {"$each": [entry], "$slice": -10},
            "nova.recent_transaction_ids": {"$each": [marker], "$slice": -5000},
        }},
    )

async def transfer(sender_id: int, recipient_address: str, amount_value, key: str, comment: str = "") -> dict:
    sender_id = int(sender_id)
    value = amount(amount_value)
    normalized_comment = (comment or "")[:180]
    existing = await find_idempotent(sender_id, key, "transfer")
    if existing:
        p = existing.get("payload") or {}
        receiver = await users().find_one({"nova.wallet_address": recipient_address}, {"user_id": 1})
        if (not receiver or int(receiver.get("user_id", -1)) != int(p.get("recipient_id", -2))
                or str(p.get("amount")) != str(value) or p.get("comment", "") != normalized_comment):
            raise ValueError("This idempotency key has already been used for a different transfer")
        op = await operation_result(existing["operation_id"])
        if op and op.get("status") == "complete":
            return {"operation_id": existing["operation_id"], "status": "complete", "amount": p["amount"],
                    "fee": p["fee"], "recipient_id": int(p["recipient_id"]), "duplicate": True}
        if op and op.get("status") == "failed":
            raise ValueError(op.get("error") or "This transfer failed")
        await recover_transfer(op or {"_id": existing["operation_id"], "kind": "transfer", "payload": p})
        return {"operation_id": existing["operation_id"], "status": "complete", "amount": p["amount"],
                "fee": p["fee"], "recipient_id": int(p["recipient_id"]), "duplicate": True}
    await require_active(sender_id)
    settings = await get_settings()
    if value < amount(settings["min_transfer"]):
        raise ValueError(f"Minimum transfer is {fmt(settings['min_transfer'])} NOVA")
    if value <= 0:
        raise ValueError("Transfer amount must be greater than zero")
    if value > amount(__import__("config").MAX_TRANSFER_AMOUNT):
        raise ValueError("Amount is too large")
    sender = await users().find_one({"user_id": sender_id, "nova.wallet_address": {"$exists": True}}, {"nova.wallet_address": 1, "display_name": 1})
    receiver = await users().find_one({"nova.wallet_address": recipient_address}, {"user_id": 1, "display_name": 1, "first_name": 1, "nova.wallet_address": 1})
    if not sender or not receiver:
        raise ValueError("Wallet address was not found")
    recipient_id = int(receiver["user_id"])
    if recipient_id == sender_id:
        raise ValueError("You cannot transfer Nova to your own wallet")
    fee = fee_for(value, settings["transfer_fee_percent"], settings["transfer_fee_cap"])
    total = value + fee
    opid, row, created = await begin_idempotent(sender_id, key, "transfer", {
        "sender_id": sender_id, "recipient_id": recipient_id, "amount": str(value),
        "fee": str(fee), "total": str(total), "comment": normalized_comment,
    })
    if not created:
        op = await operation_result(opid)
        if op and op.get("status") == "complete":
            return {"operation_id": opid, "status": "complete", "amount": str(value), "fee": str(fee), "recipient_id": recipient_id, "duplicate": True}
        if op and op.get("status") == "failed":
            raise ValueError(op.get("error") or "This transfer failed")
    try:
        # Each effect is keyed separately. Retrying after a crash cannot double-apply it.
        await apply_wallet_delta(sender_id, f"{opid}:sender", -total, require_available=True)
        await update_operation(opid, step="sender_debited")
        await apply_wallet_delta(recipient_id, f"{opid}:recipient", value)
        await update_operation(opid, step="recipient_credited")
        if fee:
            await change_treasury(f"{opid}:treasury", fee)
        await update_operation(opid, step="treasury_credited")
        now = utcnow()
        tx = {"id": opid, "type": "transfer_in", "amount": str(value), "fee": "0.00", "peer_id": sender_id,
              "comment": (comment or "")[:180], "at": now}
        await _push_recent(recipient_id, opid, tx)
        tx_out = {"id": opid, "type": "transfer_out", "amount": str(value), "fee": str(fee), "total_debit": str(total),
                  "peer_id": recipient_id, "comment": (comment or "")[:180], "at": now}
        await _push_recent(sender_id, opid, tx_out)
        await wallets_ledger().update_one({"_id": opid}, {"$setOnInsert": {"kind": "transfer", "from_id": sender_id, "to_id": recipient_id,
                                           "amount": mongo(value), "fee": mongo(fee), "comment": (comment or "")[:180], "created_at": now,
                                           "expire_at": now + timedelta(days=14)}}, upsert=True)
        await transaction_log("Transfer", {"Operation": opid, "From": sender_id, "To": recipient_id,
                                            "Amount": fmt(value), "Fee": fmt(fee), "Total charged": fmt(total), "Comment": comment or "—"}, event_id=opid)
        await complete_operation(opid, result={"amount": str(value), "fee": str(fee)})
        return {"operation_id": opid, "status": "complete", "amount": str(value), "fee": str(fee), "recipient_id": recipient_id}
    except Exception as exc:
        # Do not mark failed after any irreversible effect; leave pending for recovery.
        op = await operation_result(opid)
        debit_marker = await users().find_one({"user_id": sender_id, "nova.applied_ops": f"{opid}:sender"}, {"_id": 1})
        if not debit_marker and (not op or not op.get("step")):
            await fail_operation(opid, str(exc))
        raise

async def recover_transfer(op: dict) -> None:
    p = op.get("payload") or {}
    if op.get("kind") != "transfer":
        return
    opid = op["_id"]
    sender_id, recipient_id = int(p["sender_id"]), int(p["recipient_id"])
    value, fee, total = amount(p["amount"]), amount(p["fee"]), amount(p["total"])
    try:
        await apply_wallet_delta(sender_id, f"{opid}:sender", -total, require_available=True)
    except ValueError as exc:
        await fail_operation(opid, str(exc))
        raise
    await apply_wallet_delta(recipient_id, f"{opid}:recipient", value)
    if fee:
        await change_treasury(f"{opid}:treasury", fee)
    now = utcnow()
    await _push_recent(recipient_id, opid, {"id": opid, "type": "transfer_in", "amount": str(value), "peer_id": sender_id, "comment": p.get("comment", ""), "at": now})
    await _push_recent(sender_id, opid, {"id": opid, "type": "transfer_out", "amount": str(value), "fee": str(fee), "peer_id": recipient_id, "comment": p.get("comment", ""), "at": now})
    now = utcnow()
    await wallets_ledger().update_one({"_id": opid}, {"$setOnInsert": {"kind": "transfer", "from_id": sender_id, "to_id": recipient_id,
                                       "amount": mongo(value), "fee": mongo(fee), "comment": p.get("comment", ""), "created_at": now,
                                       "expire_at": now + timedelta(days=14)}}, upsert=True)
    await transaction_log("Recovered transfer", {"Operation": opid, "From": sender_id, "To": recipient_id, "Amount": fmt(value), "Fee": fmt(fee)}, event_id=opid)
    await complete_operation(opid, result={"amount": str(value), "fee": str(fee)})
