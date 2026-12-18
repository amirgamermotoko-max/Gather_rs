from __future__ import annotations
from datetime import timedelta
from bson.decimal128 import Decimal128
from nova.core.db import admin_access, admin_logs, users, pending_ops, treasury
from nova.core.identity import new_wallet_address, ensure_wallet_for_user
from nova.core.money import amount, fmt, mongo, dec
from nova.core.wallet import apply_wallet_delta, change_treasury, add_recent_transaction
from nova.core.logging import admin_activity, transaction_log
from nova.core.operations import begin_idempotent, complete_operation, fail_operation, update_operation
from nova.core.time import utcnow

PERMISSIONS = {"ngive", "nburn", "ninfo"}

async def ensure_treasury() -> dict:
    doc = await treasury().find_one({"_id": "main"})
    if not doc or not doc.get("address"):
        address = new_wallet_address()
        await treasury().update_one({"_id": "main", "address": {"$in": [None, ""]}}, {"$set": {"address": address}})
        doc = await treasury().find_one({"_id": "main"})
    return doc or {}

async def admin_permissions(user_id: int) -> set[str]:
    doc = await admin_access().find_one({"user_id": int(user_id), "active": True})
    return set(doc.get("permissions") or []) if doc else set()

async def grant_admin(user_id: int, permissions: list[str], granted_by: int) -> dict:
    clean = sorted(set(permissions) & PERMISSIONS)
    now = utcnow()
    user = await users().find_one({"user_id": int(user_id)}, {"display_name": 1, "first_name": 1, "username": 1})
    if not user:
        raise ValueError("Player must start the Game Bot before Nova admin access is assigned")
    row = {"user_id": int(user_id), "permissions": clean, "active": True, "granted_by": int(granted_by), "created_at": now, "updated_at": now,
           "display_name": user.get("display_name") or user.get("first_name") or "Player", "username": user.get("username")}
    await admin_access().update_one({"user_id": int(user_id)}, {"$set": row}, upsert=True)
    await admin_activity(granted_by, "admin_granted", {"target_user_id": int(user_id), "permissions": ", ".join(clean) or "none"})
    return row

async def revoke_admin(user_id: int, revoked_by: int) -> bool:
    old = await admin_access().find_one({"user_id": int(user_id)})
    if not old:
        return False
    await admin_access().delete_one({"user_id": int(user_id)})
    await admin_activity(revoked_by, "admin_revoked", {"target_user_id": int(user_id), "permissions": ", ".join(old.get("permissions") or [])})
    return True

async def list_admins() -> list[dict]:
    return await admin_access().find({"active": True}).sort("created_at", 1).to_list(length=500)

async def admin_info(user_id: int) -> dict:
    rows = await admin_logs().find({"admin_id": int(user_id)}).sort("created_at", -1).limit(200).to_list(length=200)
    counts = {}
    for row in rows:
        counts[row.get("action", "other")] = counts.get(row.get("action", "other"), 0) + 1
    return {"admin_id": int(user_id), "count": len(rows), "categories": counts, "activities": rows}

async def _process_admin_give(opid: str) -> dict:
    op = await pending_ops().find_one({"_id": opid})
    if not op:
        raise ValueError("Admin operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"operation_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Admin mint failed")
    p = op["payload"]
    target_id, admin_id, value = int(p["target_id"]), int(p["admin_id"]), amount(p["amount"])
    await ensure_wallet_for_user(target_id)
    await apply_wallet_delta(target_id, f"{opid}:mint", value)
    now = utcnow()
    await add_recent_transaction(target_id, {"id": opid, "type": "admin_give", "amount": str(value), "peer_id": admin_id, "at": now}, f"recent:{opid}")
    result = {"operation_id": opid, "target_id": target_id, "amount": str(value)}
    await admin_activity(admin_id, "ngive", {"target_user_id": target_id, "amount": fmt(value)}, event_id=f"{opid}:adminlog")
    await transaction_log("Admin mint", {"Admin": admin_id, "Target": target_id, "Minted": fmt(value), "Operation": opid}, event_id=opid)
    await complete_operation(opid, result=result)
    return result

async def admin_give(target_id: int, amount_value, admin_id: int, key: str) -> dict:
    value = amount(amount_value)
    if value <= 0:
        raise ValueError("Amount must be greater than zero")
    target_id, admin_id = int(target_id), int(admin_id)
    await ensure_wallet_for_user(target_id)
    opid, _row, _created = await begin_idempotent(admin_id, key, "admin_give", {
        "target_id": target_id, "amount": str(value), "admin_id": admin_id,
    })
    return await _process_admin_give(opid)

async def _process_admin_burn(opid: str) -> dict:
    op = await pending_ops().find_one({"_id": opid})
    if not op:
        raise ValueError("Admin operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"operation_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Admin burn failed")
    p = op["payload"]
    target_id, admin_id, value = int(p["target_id"]), int(p["admin_id"]), amount(p["amount"])
    await ensure_wallet_for_user(target_id)
    await apply_wallet_delta(target_id, f"{opid}:debit", -value, require_available=True)
    await update_operation(opid, step="player_debited")
    await change_treasury(f"{opid}:treasury", value)
    now = utcnow()
    await add_recent_transaction(target_id, {"id": opid, "type": "admin_burn", "amount": str(value), "peer_id": admin_id, "at": now}, f"recent:{opid}")
    result = {"operation_id": opid, "target_id": target_id, "amount": str(value)}
    await admin_activity(admin_id, "nburn", {"target_user_id": target_id, "amount": fmt(value)}, event_id=f"{opid}:adminlog")
    await transaction_log("Admin treasury transfer", {"Admin": admin_id, "Target": target_id, "Moved to Treasury": fmt(value), "Operation": opid}, event_id=opid)
    await complete_operation(opid, result=result)
    return result

async def admin_burn(target_id: int, amount_value, admin_id: int, key: str) -> dict:
    value = amount(amount_value)
    if value <= 0:
        raise ValueError("Amount must be greater than zero")
    target_id, admin_id = int(target_id), int(admin_id)
    await ensure_wallet_for_user(target_id)
    opid, _row, _created = await begin_idempotent(admin_id, key, "admin_burn", {
        "target_id": target_id, "amount": str(value), "admin_id": admin_id,
    })
    try:
        return await _process_admin_burn(opid)
    except ValueError as exc:
        op = await pending_ops().find_one({"_id": opid})
        if op and not op.get("step"):
            await fail_operation(opid, str(exc))
        raise

async def _process_treasury_transfer(opid: str) -> dict:
    op = await pending_ops().find_one({"_id": opid})
    if not op:
        raise ValueError("Treasury operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"operation_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Treasury transfer failed")
    p = op["payload"]
    owner_id, target_id, value = int(p["owner_id"]), int(p["target_id"]), amount(p["amount"])
    await ensure_wallet_for_user(target_id)
    await change_treasury(f"{opid}:treasury", -value, require_balance=True)
    await update_operation(opid, step="treasury_debited")
    await apply_wallet_delta(target_id, f"{opid}:user", value)
    now = utcnow()
    await add_recent_transaction(target_id, {"id": opid, "type": "treasury_transfer", "amount": str(value), "at": now}, f"recent:{opid}")
    result = {"operation_id": opid, "target_id": target_id, "amount": str(value)}
    await admin_activity(owner_id, "treasury_transfer", {"target_user_id": target_id, "amount": fmt(value)}, event_id=f"{opid}:adminlog")
    await transaction_log("Treasury transfer", {"Owner": owner_id, "Target": target_id, "Amount": fmt(value), "Operation": opid}, event_id=opid)
    await complete_operation(opid, result=result)
    return result

async def treasury_transfer(target_id: int, amount_value, owner_id: int, key: str) -> dict:
    value = amount(amount_value)
    if value <= 0:
        raise ValueError("Amount must be greater than zero")
    target_id, owner_id = int(target_id), int(owner_id)
    await ensure_wallet_for_user(target_id)
    opid, _row, _created = await begin_idempotent(owner_id, key, "treasury_transfer", {
        "owner_id": owner_id, "target_id": target_id, "amount": str(value),
    })
    try:
        return await _process_treasury_transfer(opid)
    except ValueError as exc:
        op = await pending_ops().find_one({"_id": opid})
        if op and not op.get("step"):
            await fail_operation(opid, str(exc))
        raise

async def _process_treasury_burn(opid: str) -> dict:
    op = await pending_ops().find_one({"_id": opid})
    if not op:
        raise ValueError("Treasury operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"operation_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Treasury burn failed")
    p = op["payload"]
    owner_id, value = int(p["owner_id"]), amount(p["amount"])
    await change_treasury(f"{opid}:treasury", -value, require_balance=True)
    await update_operation(opid, step="treasury_debited")
    # Second effect has its own marker in the Treasury document.
    result = await treasury().update_one({"_id": "main", "burn_ops": {"$ne": opid}}, {
        "$inc": {"burned_total": mongo(value)},
        "$push": {"burn_ops": {"$each": [opid], "$slice": -5000}},
    })
    if result.modified_count != 1 and not await treasury().find_one({"_id": "main", "burn_ops": opid}, {"_id": 1}):
        raise RuntimeError("Could not record Treasury burn")
    out = {"operation_id": opid, "burned": str(value)}
    await admin_activity(owner_id, "treasury_burn", {"amount": fmt(value)}, event_id=f"{opid}:adminlog")
    await transaction_log("Treasury burned", {"Owner": owner_id, "Burned": fmt(value), "Operation": opid}, event_id=opid)
    await complete_operation(opid, result=out)
    return out

async def treasury_burn(amount_value, owner_id: int, key: str) -> dict:
    value = amount(amount_value)
    if value <= 0:
        raise ValueError("Amount must be greater than zero")
    owner_id = int(owner_id)
    opid, _row, _created = await begin_idempotent(owner_id, key, "treasury_burn", {
        "owner_id": owner_id, "amount": str(value),
    })
    try:
        return await _process_treasury_burn(opid)
    except ValueError as exc:
        op = await pending_ops().find_one({"_id": opid})
        if op and not op.get("step"):
            await fail_operation(opid, str(exc))
        raise

async def recover_admin_ops() -> int:
    rows = await pending_ops().find({"kind": {"$in": ["admin_give", "admin_burn", "treasury_transfer", "treasury_burn"]}, "status": "pending"}).limit(200).to_list(length=200)
    recovered = 0
    for row in rows:
        try:
            if row["kind"] == "admin_give":
                await _process_admin_give(row["_id"])
            elif row["kind"] == "admin_burn":
                await _process_admin_burn(row["_id"])
            elif row["kind"] == "treasury_transfer":
                await _process_treasury_transfer(row["_id"])
            elif row["kind"] == "treasury_burn":
                await _process_treasury_burn(row["_id"])
            recovered += 1
        except ValueError as exc:
            current = await pending_ops().find_one({"_id": row["_id"]})
            if current and not current.get("step"):
                await fail_operation(row["_id"], str(exc))
        except Exception:
            import logging
            logging.getLogger("nova.admin").exception("Admin operation recovery failed: %s", row.get("_id"))
    return recovered
