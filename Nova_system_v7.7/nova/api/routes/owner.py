from __future__ import annotations
from datetime import timedelta
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from nova.api.schemas import SettingsUpdateIn, AirdropCreateIn, TreasuryTransferIn, TreasuryBurnIn, OwnerClubGrantIn, LootboxFreeGrantIn, OwnerUserBalanceAdjustIn
from nova.core.security import current_user
from nova.core.db import users, treasury, marketplace, auctions, airdrops, wallets_ledger, admin_logs
from nova.core.wallet import treasury_snapshot
from nova.core.settings import get_settings, update_settings
from nova.core.rewards import create_airdrop
from nova.core.lootbox import grant_named_free_open
from nova.core.admin import treasury_transfer, treasury_burn
from nova.core.market import sweep_marketplace
from nova.core.auction import sweep_auctions
from nova.core.money import dec, fmt, rounded_amount, amount, mongo
from nova.core.identity import ensure_wallet_for_user
from nova.core.logging import admin_activity, transaction_log
from nova.core.time import utcnow
import config

router = APIRouter(prefix="/api/owner", tags=["owner"])

def owner_only(tg: dict) -> int:
    uid = int(tg["id"])
    if not config.OWNER_ID or uid != int(config.OWNER_ID):
        raise HTTPException(status_code=403, detail="Owner access required")
    return uid

@router.get("/overview")
async def overview(tg=Depends(current_user)):
    owner_id = owner_only(tg)
    pipeline = [{"$match": {"nova.wallet_address": {"$exists": True}}}, {"$group": {
        "_id": None, "wallets": {"$sum": 1},
        "available": {"$sum": {"$ifNull": ["$nova.balance", 0]}},
        "locked": {"$sum": {"$ifNull": ["$nova.locked_balance", 0]}},
        "mean_balance": {"$avg": {"$add": [{"$ifNull": ["$nova.balance", 0]}, {"$ifNull": ["$nova.locked_balance", 0]}]}},
    }}]
    rows = await (await users().aggregate(pipeline)).to_list(length=1)
    row = rows[0] if rows else {}
    t = await treasury_snapshot()
    counts = {
        "active_marketplace": await marketplace().count_documents({"status": "active"}),
        "active_auctions": await auctions().count_documents({"status": "active"}),
        "airdrop_codes": await airdrops().count_documents({"status": "active"}),
        "admins": await __import__("nova.core.db", fromlist=["admin_access"]).admin_access().count_documents({"active": True}),
        "pending_purchase_requests": await marketplace().count_documents({"status": "settling"}),
        "players": await users().count_documents({"nova.wallet_address": {"$type": "string"}}),
    }
    available = rounded_amount(row.get("available"))
    locked = rounded_amount(row.get("locked"))
    return {"owner_id": owner_id, "wallets": int(row.get("wallets", 0)), "available_supply": str(available),
            "locked_supply": str(locked), "circulating_supply": str(available + locked),
            "average_wallet": str(rounded_amount(row.get("mean_balance"))), "treasury": t, "counts": counts,
            "recent_admin_activity": await admin_logs().count_documents({"created_at": {"$gte": utcnow() - timedelta(days=1)}}),
            "generated_at": utcnow().isoformat()}

@router.get("/settings")
async def owner_settings(tg=Depends(current_user)):
    owner_only(tg)
    return await get_settings()

@router.patch("/settings")
async def owner_settings_update(payload: SettingsUpdateIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    try:
        result = await update_settings(payload.values)
        from nova.core.logging import admin_activity
        await admin_activity(owner_id, "settings_updated", {"keys": ", ".join(payload.values.keys())})
        return result
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/cleanup")
async def owner_cleanup(tg=Depends(current_user)):
    owner_id = owner_only(tg)
    market_result = await sweep_marketplace()
    auction_result = await sweep_auctions()
    from nova.core.logging import cleanup_admin_logs, admin_activity
    admin_removed = await cleanup_admin_logs()
    await admin_activity(owner_id, "manual_cleanup", {"marketplace": market_result, "auctions": auction_result, "admin_logs_removed": admin_removed})
    return {"status": "complete", "marketplace": market_result, "auctions": auction_result, "admin_logs_removed": admin_removed}

@router.get("/airdrops")
async def owner_airdrops(tg=Depends(current_user)):
    owner_only(tg)
    rows = await airdrops().find({}).sort("created_at", -1).limit(100).to_list(length=100)
    return [{"code": r["_id"], "reward": str(dec(r["reward"])), "max_uses": r.get("max_uses"), "custom_limit": bool(r.get("custom_limit", True)), "used_count": int(r.get("used_count", 0)), "status": r.get("status"), "created_at": r.get("created_at").isoformat() if r.get("created_at") else None} for r in rows]

@router.post("/airdrops")
async def owner_create_airdrop(payload: AirdropCreateIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    try:
        row = await create_airdrop(payload.code, payload.reward, payload.max_uses, owner_id)
        from nova.core.logging import admin_activity
        await admin_activity(owner_id, "airdrop_created", row)
        return row
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/lootbox/free-open")
async def owner_grant_lootbox_free_open(payload: LootboxFreeGrantIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    try:
        result = await grant_named_free_open(owner_id, payload.box_id, payload.target, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    from nova.core.logging import admin_activity
    await admin_activity(owner_id, "lootbox_free_open_granted", result)
    return result

@router.post("/treasury/transfer")
async def owner_treasury_transfer(payload: TreasuryTransferIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    try:
        return await treasury_transfer(payload.user_id, payload.amount, owner_id, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/treasury/burn")
async def owner_treasury_burn(payload: TreasuryBurnIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    try:
        return await treasury_burn(payload.amount, owner_id, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/nova-club/grant")
async def owner_grant_nova_club(payload: OwnerClubGrantIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    from nova.core.club import grant_club
    try:
        result = await grant_club(payload.user_id, payload.days, owner_id, payload.idempotency_key)
        from nova.core.logging import admin_activity
        await admin_activity(owner_id, "nova_club_granted", result)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/treasury")
async def owner_treasury(tg=Depends(current_user)):
    owner_only(tg)
    doc = await treasury().find_one({"_id": "main"}) or {}
    return {"address": doc.get("address"), "balance": str(dec(doc.get("balance"))), "burned_total": str(dec(doc.get("burned_total")))}



def _date_iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else (str(value) if value else None)


def _owner_user_transaction(item):
    row = dict(item or {})
    for key, value in list(row.items()):
        if hasattr(value, "to_decimal"):
            row[key] = str(value.to_decimal())
        elif hasattr(value, "isoformat"):
            row[key] = value.isoformat()
        elif isinstance(value, dict):
            row[key] = _owner_user_transaction(value)
        elif isinstance(value, list):
            row[key] = [_owner_user_transaction(x) if isinstance(x, dict) else str(x) for x in value]
        elif value is not None and not isinstance(value, (str, int, float, bool)):
            row[key] = str(value)
    return row


@router.get("/users/lookup")
async def owner_user_lookup(query: str, tg=Depends(current_user)):
    owner_only(tg)
    selector = str(query or "").strip()
    if selector.isdigit():
        doc = await users().find_one({"user_id": int(selector)})
    elif selector.startswith("nova_") and len(selector) == 32:
        doc = await users().find_one({"nova.wallet_address": selector})
    else:
        raise HTTPException(status_code=400, detail="Enter a Telegram user ID or a complete Nova wallet address")
    if not doc:
        raise HTTPException(status_code=404, detail="Player not found")
    uid = int(doc.get("user_id") or 0)
    nova = doc.get("nova") or {}
    club = nova.get("club") or {}
    created = doc.get("created_at") or nova.get("created_at")
    active_marketplace = await marketplace().count_documents({"seller_id": uid, "status": "active"})
    active_auctions = await auctions().count_documents({"seller_id": uid, "status": "active"})
    active_bids = await auctions().count_documents({"highest_bidder_id": uid, "status": "active"})
    purchase_requests = await marketplace().count_documents({"buyer_id": uid, "status": "settling"})
    name = doc.get("display_name") or " ".join(x for x in (doc.get("first_name"), doc.get("last_name")) if x) or "Player"
    return {
        "user_id": uid, "name": name, "username": doc.get("username"),
        "wallet_address": nova.get("wallet_address"),
        "available_balance": str(dec(nova.get("balance"))),
        "locked_balance": str(dec(nova.get("locked_balance"))),
        "cashback_balance": str(dec(nova.get("cashback_balance"))),
        "card_count": len(doc.get("harem") or []) + len(doc.get("nova_locked_cards") or []),
        "active_marketplace_listings": active_marketplace,
        "active_auctions": active_auctions,
        "active_bids": active_bids,
        "pending_purchase_requests": purchase_requests,
        "created_at": _date_iso(created),
        "club_expires_at": _date_iso(club.get("expires_at")),
        "ban_status": bool(doc.get("ban")),
        "recent_transactions": [_owner_user_transaction(x) for x in (nova.get("recent_transactions") or [])[-15:][::-1]],
    }


@router.post("/users/balance-adjust")
async def owner_user_balance_adjust(payload: OwnerUserBalanceAdjustIn, tg=Depends(current_user)):
    owner_id = owner_only(tg)
    uid = int(payload.user_id)
    try:
        deltas = {
            "balance": amount(payload.available_delta),
            "locked_balance": amount(payload.locked_delta),
            "cashback_balance": amount(payload.cashback_delta),
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Enter valid balance changes with up to two decimal places") from exc
    if not any(deltas.values()):
        raise HTTPException(status_code=400, detail="At least one balance change must be non-zero")
    if not await users().find_one({"user_id": uid}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Player not found")
    try:
        await ensure_wallet_for_user(uid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    marker = f"owner-balance-adjust:{payload.idempotency_key}"
    now = utcnow()
    item = {"id": marker, "type": "owner_balance_adjustment", "amount": str(sum(deltas.values(), Decimal("0.00"))),
            "available_delta": str(deltas["balance"]), "locked_delta": str(deltas["locked_balance"]),
            "cashback_delta": str(deltas["cashback_balance"]), "peer_id": owner_id, "at": now}
    audit_details = {
        "target_user_id": uid, "available_delta": str(deltas["balance"]),
        "locked_delta": str(deltas["locked_balance"]), "cashback_delta": str(deltas["cashback_balance"]),
    }

    async def write_audit() -> None:
        # Stable event IDs make retries safe when a Telegram/log delivery is interrupted.
        await admin_activity(owner_id, "user_balance_adjustment", audit_details, event_id=f"{marker}:admin")
        await transaction_log("Owner wallet balance adjustment", {
            "Owner": owner_id, "Player": uid, "Available delta": fmt(deltas["balance"]),
            "Locked delta": fmt(deltas["locked_balance"]), "Cashback delta": fmt(deltas["cashback_balance"]),
            "Operation": marker,
        }, event_id=marker)

    existing = await users().find_one({"user_id": uid, "nova.applied_ops": marker}, {"_id": 1})
    if existing:
        await write_audit()
        return {"status": "complete", "duplicate": True, "user_id": uid}
    query = {"user_id": uid, "nova.applied_ops": {"$ne": marker}}
    inc = {}
    for field, delta in deltas.items():
        if delta:
            inc[f"nova.{field}"] = mongo(delta)
            if delta < 0:
                query[f"nova.{field}"] = {"$gte": mongo(-delta)}
    marker_limit = int(getattr(config, "APPLIED_OPERATION_MARKER_LIMIT", 5000))
    result = await users().update_one(query, {
        "$inc": inc,
        "$push": {
            "nova.applied_ops": {"$each": [marker], "$slice": -marker_limit},
            "nova.recent_transactions": {"$each": [item], "$slice": -int(getattr(config, "RECENT_TRANSACTION_LIMIT", 20))},
            "nova.recent_transaction_ids": {"$each": [f"recent:{marker}"], "$slice": -marker_limit},
        },
    })
    if result.modified_count != 1:
        if await users().find_one({"user_id": uid, "nova.applied_ops": marker}, {"_id": 1}):
            await write_audit()
            return {"status": "complete", "duplicate": True, "user_id": uid}
        raise HTTPException(status_code=409, detail="A balance would become negative or the wallet changed concurrently; refresh and retry")
    await write_audit()
    return {"status": "complete", "duplicate": False, "user_id": uid}
