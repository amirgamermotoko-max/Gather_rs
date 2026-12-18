from __future__ import annotations
from datetime import timedelta
from decimal import Decimal
import secrets
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from nova.core.db import daily_claims, airdrops, airdrop_claims, users, pending_ops, wallets_ledger, idempotency
from nova.core.money import amount, fmt, mongo, dec
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.operations import begin_idempotent, complete_operation, fail_operation
from nova.core.time import utcnow
from nova.core.logging import transaction_log
import config

async def _prepare_daily_window(user_id: int) -> dict:
    """Reset the quota only after the 24-hour cooldown from the final claim."""
    now = utcnow()
    await daily_claims().update_one({"_id": int(user_id)}, {"$setOnInsert": {
        "reset_at": None, "count": 0, "claim_ids": [], "updated_at": now,
    }}, upsert=True)
    doc = await daily_claims().find_one({"_id": int(user_id)}) or {}
    reset_at = doc.get("reset_at")
    if reset_at and reset_at <= now:
        await daily_claims().update_one({"_id": int(user_id), "reset_at": {"$lte": now}}, {"$set": {
            "reset_at": None, "count": 0, "claim_ids": [], "updated_at": now,
        }, "$unset": {"last_claim_at": ""}})
    return await daily_claims().find_one({"_id": int(user_id)}) or {}

async def _process_daily_operation(opid: str) -> dict:
    op = await pending_ops().find_one({"_id": opid})
    if not op:
        raise ValueError("Daily reward operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"claimed": True}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Daily reward claim failed")
    p = op.get("payload") or {}
    user_id = int(p["user_id"])
    reward = amount(p["reward"])
    limit = max(1, int(p["daily_limit"]))
    now = utcnow()
    await _prepare_daily_window(user_id)
    # A previous attempt may already have minted the reward and then crashed
    # before completing the journal. Never charge a second daily slot on replay.
    minted = await users().find_one({"user_id": user_id, "nova.applied_ops": f"{opid}:mint"}, {"_id": 1})
    has_slot = await daily_claims().find_one({"_id": user_id, "claim_ids": opid}, {"_id": 1})
    if not has_slot and not minted:
        cooldown = now + timedelta(hours=24)
        reserved = await daily_claims().find_one_and_update(
            {"_id": user_id, "count": {"$lt": limit}, "reset_at": None, "claim_ids": {"$ne": opid}},
            [{"$set": {
                "count": {"$add": [{"$ifNull": ["$count", 0]}, 1]},
                "last_claim_at": now,
                "updated_at": now,
                "claim_ids": {"$slice": [{"$concatArrays": [{"$ifNull": ["$claim_ids", []]}, [opid]]}, -500]},
                "reset_at": {"$cond": [
                    {"$gte": [{"$add": [{"$ifNull": ["$count", 0]}, 1]}, limit]},
                    cooldown,
                    None,
                ]},
            }}],
            return_document=ReturnDocument.AFTER,
        )
        if not reserved:
            latest = await daily_claims().find_one({"_id": user_id}) or {}
            # A concurrent retry can win the reservation for this same op.
            if opid not in (latest.get("claim_ids") or []) and not await users().find_one(
                {"user_id": user_id, "nova.applied_ops": f"{opid}:mint"}, {"_id": 1}
            ):
                result = {"claimed": False, "count": int(latest.get("count", limit)), "limit": limit,
                          "reset_at": latest.get("reset_at").isoformat() if latest.get("reset_at") else None}
                await fail_operation(opid, "Daily reward limit reached")
                return result
    await apply_wallet_delta(user_id, f"{opid}:mint", reward)
    now = utcnow()
    await add_recent_transaction(user_id, {"id": opid, "type": "daily_reward", "amount": str(reward), "at": now}, f"recent:{opid}")
    latest = await daily_claims().find_one({"_id": user_id}) or {}
    result = {"claimed": True, "reward": str(reward), "count": int(latest.get("count", 0)), "limit": limit,
              "reset_at": latest.get("reset_at").isoformat() if latest.get("reset_at") else None}
    await complete_operation(opid, result=result)
    await wallets_ledger().update_one({"_id": opid}, {"$setOnInsert": {
        "kind": "daily_reward", "to_id": user_id, "amount": mongo(reward), "created_at": now,
        "expire_at": now + timedelta(days=14),
    }}, upsert=True)
    await transaction_log("Daily Reward", {"Player": user_id, "Minted": fmt(reward), "Claim": opid})
    return result

async def claim_daily_reward(user_id: int, key: str) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    settings = await get_settings()
    minimum, maximum = amount(settings["daily_reward_min"]), amount(settings["daily_reward_max"])
    cents_low, cents_high = int(minimum * 100), int(maximum * 100)
    reward = Decimal(cents_low + secrets.randbelow(cents_high - cents_low + 1)) / Decimal(100)
    payload = {"user_id": user_id, "reward": str(reward), "daily_limit": int(settings["daily_claims"])}
    try:
        opid, _idem, created = await begin_idempotent(user_id, key, "daily_reward", payload)
    except ValueError:
        # A duplicate request may race the first insert. Reuse the stored reward
        # only when this is the same daily-reward key; other key reuse is rejected.
        row = await idempotency().find_one({"user_id": user_id, "key": (key or "").strip()})
        if not row or row.get("kind") != "daily_reward" or int((row.get("payload") or {}).get("user_id", -1)) != user_id:
            raise
        opid, _idem, created = await begin_idempotent(user_id, key, "daily_reward", row["payload"])
    op = await pending_ops().find_one({"_id": opid})
    if op and op.get("status") == "complete":
        return {**(op.get("result") or {}), "duplicate": True}
    if op and op.get("status") == "failed":
        window = await _prepare_daily_window(user_id)
        return {"claimed": False, "count": int(window.get("count", 0)), "limit": int((op.get("payload") or {}).get("daily_limit", settings["daily_claims"])),
                "reset_at": window.get("reset_at").isoformat() if window.get("reset_at") else None}
    return await _process_daily_operation(opid)

async def create_airdrop(code: str, reward_value, max_uses: int | None, created_by: int) -> dict:
    code = (code or "").strip().upper()
    if not 3 <= len(code) <= 40 or not code.replace("_", "").replace("-", "").isalnum():
        raise ValueError("Airdrop code must be 3–40 letters or numbers")
    reward = amount(reward_value)
    if reward <= 0:
        raise ValueError("Reward must be greater than zero")
    if max_uses is not None and not 1 <= int(max_uses) <= config.MAX_AIRDROP_USES:
        raise ValueError("Max uses must be between 1 and 100,000")
    # Atlas document-size safety: a blank admin limit uses a platform ceiling
    # so the idempotency markers on a single airdrop document remain bounded.
    effective_max = int(max_uses) if max_uses is not None else config.MAX_AIRDROP_USES
    now = utcnow()
    try:
        await airdrops().insert_one({"_id": code, "reward": mongo(reward), "max_uses": effective_max, "custom_limit": max_uses is not None,
                                     "used_count": 0, "applied_claim_ids": [], "status": "active", "created_by": int(created_by), "created_at": now})
    except DuplicateKeyError as exc:
        raise ValueError("This airdrop code already exists") from exc
    return {"code": code, "reward": str(reward), "max_uses": effective_max, "custom_limit": max_uses is not None}

async def _process_airdrop_operation(claim_id: str) -> dict:
    op = await pending_ops().find_one({"_id": claim_id})
    if not op:
        raise ValueError("Airdrop operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"claimed": True}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Airdrop claim failed")
    p = op.get("payload") or {}
    user_id, code, reward = int(p["user_id"]), str(p["code"]), amount(p["reward"])
    now = utcnow()
    await airdrop_claims().update_one({"_id": claim_id}, {"$setOnInsert": {
        "code": code, "user_id": user_id, "status": "preparing", "created_at": now,
    }}, upsert=True)
    drop = await airdrops().find_one({"_id": code})
    if not drop or drop.get("status") != "active":
        await airdrop_claims().update_one({"_id": claim_id}, {"$set": {"status": "failed", "updated_at": now}})
        await fail_operation(claim_id, "Gift code is invalid or inactive")
        raise ValueError("Gift code is invalid or inactive")
    already_reserved = claim_id in (drop.get("applied_claim_ids") or [])
    if not already_reserved:
        query = {"_id": code, "status": "active", "applied_claim_ids": {"$ne": claim_id},
                 "$or": [{"max_uses": None}, {"max_uses": {"$exists": False}}, {"$expr": {"$lt": ["$used_count", "$max_uses"]}}]}
        result = await airdrops().update_one(query, {"$inc": {"used_count": 1}, "$push": {"applied_claim_ids": {"$each": [claim_id], "$slice": -config.MAX_AIRDROP_USES}}})
        if result.modified_count != 1:
            latest = await airdrops().find_one({"_id": code}) or {}
            if claim_id not in (latest.get("applied_claim_ids") or []):
                await airdrop_claims().update_one({"_id": claim_id}, {"$set": {"status": "failed", "updated_at": utcnow()}})
                await fail_operation(claim_id, "This gift code has reached its usage limit")
                raise ValueError("This gift code has reached its usage limit")
    await pending_ops().update_one({"_id": claim_id}, {"$set": {"step": "slot_reserved", "updated_at": utcnow()}})
    await apply_wallet_delta(user_id, f"{claim_id}:mint", reward)
    now = utcnow()
    await add_recent_transaction(user_id, {"id": claim_id, "type": "airdrop", "amount": str(reward), "at": now}, f"recent:{claim_id}")
    result = {"claimed": True, "reward": str(reward), "code": code}
    await airdrop_claims().update_one({"_id": claim_id}, {"$set": {"status": "complete", "reward": mongo(reward), "completed_at": now}})
    await complete_operation(claim_id, result=result)
    await wallets_ledger().update_one({"_id": claim_id}, {"$setOnInsert": {
        "kind": "airdrop", "to_id": user_id, "amount": mongo(reward), "created_at": now,
        "expire_at": now + timedelta(days=14),
    }}, upsert=True)
    await transaction_log("Airdrop redeemed", {"Player": user_id, "Code": code, "Minted": fmt(reward)})
    return result

async def redeem_airdrop(user_id: int, code_value: str) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    code = (code_value or "").strip().upper()
    drop = await airdrops().find_one({"_id": code, "status": "active"})
    if not drop:
        raise ValueError("Gift code is invalid or inactive")
    claim_id = f"airdrop:{code}:{user_id}"
    reward = dec(drop["reward"])
    now = utcnow()
    await pending_ops().update_one({"_id": claim_id}, {"$setOnInsert": {
        "kind": "airdrop", "status": "pending", "step": "preparing",
        "payload": {"user_id": user_id, "code": code, "reward": str(reward)},
        "created_at": now, "updated_at": now,
    }}, upsert=True)
    op = await pending_ops().find_one({"_id": claim_id})
    if op and op.get("status") == "complete":
        return {**(op.get("result") or {"claimed": True, "reward": str(reward), "code": code}), "duplicate": True}
    if op and op.get("status") == "failed":
        raise ValueError(op.get("error") or "This account cannot redeem this code")
    try:
        await airdrop_claims().insert_one({"_id": claim_id, "code": code, "user_id": user_id, "status": "preparing", "created_at": now})
    except DuplicateKeyError:
        # Same account/code is a single permanent claim, but an interrupted claim
        # is resumed below rather than being treated as a second redemption.
        existing = await airdrop_claims().find_one({"_id": claim_id})
        if existing and existing.get("status") == "complete":
            return {"claimed": True, "reward": str(dec(existing.get("reward"))), "code": code, "duplicate": True}
    return await _process_airdrop_operation(claim_id)

async def recover_rewards() -> int:
    rows = await pending_ops().find({"kind": {"$in": ["daily_reward", "airdrop"]}, "status": {"$in": ["pending", "preparing"]}}).limit(200).to_list(length=200)
    recovered = 0
    for row in rows:
        try:
            if row.get("kind") == "daily_reward":
                await _process_daily_operation(row["_id"])
            else:
                await _process_airdrop_operation(row["_id"])
            recovered += 1
        except ValueError:
            # An exhausted quota/code is a terminal, user-facing failure.
            continue
        except Exception:
            import logging
            logging.getLogger("nova.rewards").exception("Reward recovery failed: %s", row.get("_id"))
    return recovered
