"""Nova Club membership, 30-step login rewards and Casino Cashback wallet."""
from __future__ import annotations

import secrets
from datetime import timedelta
from decimal import Decimal, ROUND_DOWN

from nova.core.db import users, characters, settings, club_login_claims
from nova.core.money import amount, fmt, mongo, dec
from nova.core.operations import begin_idempotent, find_idempotent, complete_operation, fail_operation, due_pending_filter, defer_operation_retry
from nova.core.time import utcnow
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.logging import transaction_log


def _club_active(doc: dict | None, now=None) -> bool:
    now = now or utcnow()
    club = ((doc or {}).get("nova") or {}).get("club") or {}
    expiry = club.get("expires_at")
    return bool(expiry and expiry > now)


async def club_status(user_id: int) -> dict:
    doc = await users().find_one({"user_id": int(user_id)}, {"nova.club": 1, "nova.cashback_balance": 1}) or {}
    nova = doc.get("nova") or {}
    club = nova.get("club") or {}
    login = club.get("login") or {}
    cfg = await get_settings()
    rewards = cfg.get("club_login_rewards") or []
    day = max(1, min(30, int(login.get("next_day") or 1)))
    expiry = club.get("expires_at")
    now = utcnow()
    return {
        "active": bool(expiry and expiry > now),
        "expires_at": expiry.isoformat() if expiry else None,
        "price_per_day": str(amount(cfg.get("nova_club_price_per_day", 0))),
        "plans": cfg.get("nova_club_plans") or [{"days": 30, "price": str(amount(cfg.get("nova_club_price_per_day", 0)) * 30)}],
        "net_fee_percent": float(cfg.get("nova_club_net_fee_percent", 3.0)),
        "cashback_enabled": bool(cfg.get("cashback_enabled")),
        "cashback_percent": float(cfg.get("cashback_percent", 0)),
        "cashback_min_withdraw": str(amount(cfg.get("cashback_min_withdraw", 0))),
        "cashback_balance": str(dec(nova.get("cashback_balance"))),
        "login_day": day,
        "login_cycle": int(login.get("cycle") or 1),
        "login_claimed_today": login.get("last_claim_date") == now.date().isoformat(),
        "login_reward": rewards[day - 1] if len(rewards) >= day else None,
        "login_rewards": rewards[:30],
    }


async def purchase_club(user_id: int, days: int, key: str) -> dict:
    user_id, days = int(user_id), int(days)
    if not 1 <= days <= 365:
        raise ValueError("Nova Club duration must be between 1 and 365 days")
    await require_active(user_id)
    existing = await find_idempotent(user_id, key, "nova_club_purchase")
    if existing:
        op = await __import__("nova.core.operations", fromlist=["operation_result"]).operation_result(existing["operation_id"])
        if op and op.get("status") == "complete":
            return op.get("result") or {"status": "complete", "duplicate": True}
        return await _process_purchase(existing["operation_id"])
    cfg = await get_settings()
    plan = next((item for item in (cfg.get("nova_club_plans") or []) if int(item.get("days", 0)) == days), None)
    if not plan:
        raise ValueError("That Nova Club subscription duration is not currently available")
    price = amount(plan.get("price", 0))
    fee_percent = Decimal(str(cfg.get("nova_club_net_fee_percent", 3.0)))
    fee = amount(price * fee_percent / Decimal("100"))
    total = amount(price + fee)
    if price <= 0 or total <= 0:
        raise ValueError("Nova Club price is not configured")
    payload = {"user_id": user_id, "days": days, "price": str(price), "fee": str(fee), "total_debit": str(total)}
    operation_id, _, _ = await begin_idempotent(user_id, key, "nova_club_purchase", payload)
    return await _process_purchase(operation_id)


async def _process_purchase(operation_id: str) -> dict:
    from nova.core.db import pending_ops
    op = await pending_ops().find_one({"_id": operation_id})
    if not op:
        raise ValueError("Nova Club purchase not found")
    if op.get("status") == "complete":
        return op.get("result") or {"status": "complete"}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Nova Club purchase failed")
    payload = op.get("payload") or {}
    user_id = int(payload["user_id"])
    days = int(payload["days"])
    price = amount(payload["price"])
    fee = amount(payload.get("fee", 0))
    total_debit = amount(payload.get("total_debit", price + fee))
    try:
        await apply_wallet_delta(user_id, f"club:{operation_id}:payment", -total_debit, require_available=True)
    except ValueError as exc:
        # No debit marker means the payment did not happen; never retry a
        # permanently underfunded purchase on every maintenance tick.
        await fail_operation(operation_id, str(exc))
        raise

    # Atomically extend from the latest expiry and persist an operation marker.
    # If the process dies after this write, replay sees the marker and cannot
    # extend the same purchase twice. CAS retries also serialize concurrent buys.
    marker = f"club-purchase:{operation_id}"
    expires = None
    now = utcnow()
    for _ in range(12):
        user = await users().find_one({"user_id": user_id}, {"nova.club": 1}) or {}
        club = ((user.get("nova") or {}).get("club") or {})
        previous_ops = club.get("purchase_ops") or []
        previous_expiry = club.get("expires_at")
        if marker in previous_ops:
            expires = previous_expiry
            break
        start = previous_expiry if previous_expiry and previous_expiry > now else now
        target_expiry = start + timedelta(days=days)
        selector = {"user_id": user_id, "nova.club.purchase_ops": {"$ne": marker}}
        if previous_expiry is None:
            selector["$or"] = [{"nova.club.expires_at": {"$exists": False}}, {"nova.club.expires_at": None}]
        else:
            selector["nova.club.expires_at"] = previous_expiry
        changed = await users().update_one(selector, {
            "$set": {
                "nova.club.expires_at": target_expiry,
                "nova.club.last_purchase_at": now,
                "nova.club.last_purchase_days": days,
            },
            "$push": {"nova.club.purchase_ops": {"$each": [marker], "$slice": -5000}},
        })
        if changed.modified_count == 1:
            expires = target_expiry
            break
    if expires is None:
        # A persisted marker should normally have been visible on the next read.
        # Never report success without confirming the membership extension.
        raise RuntimeError("Nova Club expiry update did not settle; retry or contact support")

    await add_recent_transaction(user_id, {
        "id": f"club:{operation_id}", "type": "nova_club_purchase", "amount": str(total_debit), "at": now,
    }, f"recent:club:{operation_id}")
    result = {"status": "complete", "days": days, "cost": str(price), "fee": str(fee), "total_debit": str(total_debit), "expires_at": expires.isoformat(), "operation_id": operation_id}
    await complete_operation(operation_id, result=result)
    await transaction_log("Nova Club purchase", {"Player": user_id, "Days": days, "Subscription": fmt(price), "Net fee": fmt(fee), "Total debit": fmt(total_debit), "Expires": expires.isoformat(), "Operation": operation_id}, event_id=operation_id)
    return result


async def grant_club(user_id: int, days: int, owner_id: int, key: str) -> dict:
    user_id, days = int(user_id), int(days)
    key = (key or "").strip()
    if not 8 <= len(key) <= 128:
        raise ValueError("Invalid membership grant idempotency key")
    if not 1 <= days <= 3650:
        raise ValueError("Grant duration must be between 1 and 3650 days")
    now = utcnow()
    marker = f"club-grant:{key}"
    for _ in range(12):
        user = await users().find_one({"user_id": user_id}, {"nova.club": 1})
        if not user:
            raise ValueError("Target player was not found")
        club = ((user.get("nova") or {}).get("club") or {})
        previous_expiry = club.get("expires_at")
        if marker in (club.get("grant_ops") or []):
            expiry = previous_expiry
            return {"user_id": user_id, "days": days, "expires_at": expiry.isoformat() if expiry else None, "duplicate": True}
        start = previous_expiry if previous_expiry and previous_expiry > now else now
        expires = start + timedelta(days=days)
        selector = {"user_id": user_id, "nova.club.grant_ops": {"$ne": marker}}
        if previous_expiry is None:
            selector["$or"] = [{"nova.club.expires_at": {"$exists": False}}, {"nova.club.expires_at": None}]
        else:
            selector["nova.club.expires_at"] = previous_expiry
        result = await users().update_one(selector, {
            "$set": {"nova.club.expires_at": expires, "nova.club.granted_by": int(owner_id), "nova.club.granted_at": now},
            "$push": {"nova.club.grant_ops": {"$each": [marker], "$slice": -5000}},
        })
        if result.modified_count == 1:
            output = {"user_id": user_id, "days": days, "expires_at": expires.isoformat(), "duplicate": False}
            await transaction_log("Nova Club owner grant", {"Owner": int(owner_id), "Player": user_id, "Days": days, "Expires": expires.isoformat(), "Reference": marker})
            return output
    raise RuntimeError("Nova Club grant could not be committed; refresh and retry")


async def _award_login_reward(user_id: int, marker: str, reward: dict) -> dict:
    kind = str(reward.get("type") or "")
    if kind == "nova":
        value = amount(reward.get("amount", 0))
        if value <= 0:
            raise ValueError("Configured NOVA login reward must be positive")
        await apply_wallet_delta(user_id, f"{marker}:nova", value)
        await add_recent_transaction(user_id, {"id": marker, "type": "club_login_reward", "amount": str(value), "at": utcnow()}, f"recent:{marker}")
        return {"type": "nova", "amount": str(value)}
    if kind == "cards":
        rarity_id = int(reward.get("rarity_id", -1))
        claim_doc = await club_login_claims().find_one({"_id": marker}) or {}
        selected = claim_doc.get("character_id")
        if selected is None:
            found = await characters().aggregate([{"$match": {"rarity_id": rarity_id}}, {"$sample": {"size": 1}}, {"$project": {"character_id": 1, "name": 1}}]).to_list(length=1)
            if not found:
                raise ValueError("No card is available for the configured login reward rarity")
            char = found[0]
            await club_login_claims().update_one({"_id": marker, "character_id": {"$exists": False}}, {"$set": {"character_id": int(char["character_id"]), "character_name": char.get("name") or "Card"}})
            claim_doc = await club_login_claims().find_one({"_id": marker}) or {}
            selected = claim_doc.get("character_id")
        char = await characters().find_one({"character_id": int(selected)}, {"character_id": 1, "name": 1}) or {"character_id": int(selected), "name": "Card"}
        applied = await users().update_one({"user_id": user_id, "nova.club_reward_ops": {"$ne": marker}}, [
            {"$set": {
                "harem": {"$concatArrays": [{"$ifNull": ["$harem", []]}, {"$literal": [int(char["character_id"])]}]},
                "nova.club_reward_ops": {"$slice": [{"$concatArrays": [{"$ifNull": ["$nova.club_reward_ops", []]}, {"$literal": [marker]}]}, -5000]},
            }}
        ])
        return {"type": "cards", "character_id": int(char["character_id"]), "name": char.get("name") or "Card", "already_applied": applied.modified_count == 0}
    if kind == "lootbox":
        box_id = str(reward.get("box_id") or "")
        if not box_id or not box_id.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Configured LootBox login reward needs a valid box ID")
        field = f"nova.lootbox_inventory.{box_id}"
        await users().update_one({"user_id": user_id, "nova.club_reward_ops": {"$ne": marker}}, {
            "$inc": {field: 1}, "$push": {"nova.club_reward_ops": {"$each": [marker], "$slice": -5000}},
        })
        return {"type": "lootbox", "box_id": box_id, "quantity": 1}
    raise ValueError("Login reward type must be nova, cards, or lootbox")


async def claim_login_reward(user_id: int) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    now = utcnow()
    today = now.date().isoformat()
    cfg = await get_settings()
    rewards = cfg.get("club_login_rewards") or []
    if len(rewards) != 30:
        raise ValueError("Nova Club login rewards are not configured for all 30 days")
    await users().update_one({"user_id": user_id, "nova.club.login.next_day": {"$exists": False}}, {"$set": {"nova.club.login.next_day": 1, "nova.club.login.cycle": 1}})
    doc = await users().find_one({"user_id": user_id}, {"nova.club.login": 1, "nova.club.expires_at": 1}) or {}
    login = (((doc.get("nova") or {}).get("club") or {}).get("login") or {})
    if login.get("last_claim_date") == today:
        raise ValueError("Today's Nova Club login reward has already been claimed")
    day = max(1, min(30, int(login.get("next_day") or 1)))
    cycle = max(1, int(login.get("cycle") or 1))
    marker = f"club-login:{user_id}:{cycle}:{day}"
    reward = rewards[day - 1]
    # Insert a stable claim journal first; duplicate requests resume the same grant.
    try:
        await club_login_claims().insert_one({"_id": marker, "user_id": user_id, "cycle": cycle, "day": day, "reward": reward, "status": "pending", "created_at": now})
    except Exception as exc:
        from pymongo.errors import DuplicateKeyError
        if not isinstance(exc, DuplicateKeyError):
            raise
    claim = await club_login_claims().find_one({"_id": marker}) or {}
    if claim.get("status") == "complete":
        return claim.get("result") or {"day": day, "cycle": cycle, "duplicate": True}
    result = await _award_login_reward(user_id, marker, claim.get("reward") or reward)
    next_day = 1 if day == 30 else day + 1
    next_cycle = cycle + 1 if day == 30 else cycle
    progress = await users().update_one({
        "user_id": user_id,
        "nova.club.expires_at": {"$gt": now},
        "nova.club.login.next_day": day,
        "nova.club.login.cycle": cycle,
        "nova.club.login.last_claim_date": {"$ne": today},
    }, {"$set": {
        "nova.club.login.next_day": next_day,
        "nova.club.login.cycle": next_cycle,
        "nova.club.login.last_claim_date": today,
        "nova.club.login.last_reward_at": now,
    }})
    if progress.modified_count != 1:
        latest = await users().find_one({"user_id": user_id}, {"nova.club.login": 1}) or {}
        latest_login = (((latest.get("nova") or {}).get("club") or {}).get("login") or {})
        if latest_login.get("last_claim_date") != today:
            raise RuntimeError("Login reward progress could not be saved; contact support")
    response = {"day": day, "cycle": cycle, "reward": result, "next_day": next_day, "cycle_completed": day == 30}
    await club_login_claims().update_one({"_id": marker}, {"$set": {"status": "complete", "result": response, "completed_at": utcnow()}})
    return response


async def credit_cashback(user_id: int, lost_amount, operation_id: str) -> Decimal:
    """Credit a percentage of net losses to active Club members, exactly once."""
    user_id = int(user_id)
    loss = amount(lost_amount)
    if loss <= 0:
        return Decimal("0.00")
    cfg = await get_settings()
    if not cfg.get("cashback_enabled"):
        return Decimal("0.00")
    if not 0 <= float(cfg.get("cashback_percent", 0)) <= 100:
        return Decimal("0.00")
    cash = (loss * Decimal(str(cfg.get("cashback_percent", 0))) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    if cash <= 0:
        return Decimal("0.00")
    marker = f"cashback:{operation_id}"
    result = await users().update_one({
        "user_id": user_id,
        "nova.club.expires_at": {"$gt": utcnow()},
        "nova.cashback_ops": {"$ne": marker},
    }, {
        "$inc": {"nova.cashback_balance": mongo(cash)},
        "$push": {"nova.cashback_ops": {"$each": [marker], "$slice": -5000}},
    })
    if result.modified_count == 1:
        return cash
    # A retry after a process interruption must report the already-credited
    # amount while never incrementing the cashback wallet a second time.
    already_credited = await users().find_one(
        {"user_id": user_id, "nova.cashback_ops": marker}, {"_id": 1}
    )
    return cash if already_credited else Decimal("0.00")


async def withdraw_cashback(user_id: int, key: str) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    key = (key or "").strip()
    if not 8 <= len(key) <= 128:
        raise ValueError("Invalid idempotency key")
    marker = f"cashback-withdraw:{key}"
    user = await users().find_one({"user_id": user_id}, {"nova.cashback_balance": 1}) or {}
    nova = user.get("nova") or {}
    previous = await users().find_one({"user_id": user_id, "nova.cashback_withdraw_ops": marker}, {"_id": 1})
    if previous:
        return {"status": "complete", "duplicate": True}
    cfg = await get_settings()
    minimum = amount(cfg.get("cashback_min_withdraw", 0))
    balance = amount(nova.get("cashback_balance", 0))
    if balance < minimum or balance <= 0:
        raise ValueError(f"Cashback withdrawal requires at least {fmt(minimum)} NOVA")
    result = await users().update_one({
        "user_id": user_id, "nova.cashback_balance": mongo(balance),
        "nova.cashback_withdraw_ops": {"$ne": marker},
    }, {
        "$inc": {"nova.cashback_balance": mongo(-balance), "nova.balance": mongo(balance)},
        "$push": {"nova.cashback_withdraw_ops": {"$each": [marker], "$slice": -5000}},
    })
    if result.modified_count != 1:
        raise ValueError("Cashback balance changed. Refresh and try again")
    await add_recent_transaction(user_id, {"id": marker, "type": "cashback_withdraw", "amount": str(balance), "at": utcnow()}, f"recent:{marker}")
    await transaction_log("Casino Cashback withdrawal", {"Player": user_id, "Amount": fmt(balance), "Reference": marker}, event_id=marker)
    latest = await users().find_one({"user_id": user_id}, {"nova.cashback_balance": 1}) or {}
    current = (latest.get("nova") or {}).get("cashback_balance", 0)
    return {"status": "complete", "amount": str(balance), "cashback_balance": str(amount(current))}


async def recover_club_ops() -> int:
    from nova.core.db import pending_ops
    rows = await pending_ops().find(due_pending_filter("nova_club_purchase")).sort("updated_at", 1).limit(100).to_list(length=100)
    recovered = 0
    for row in rows:
        try:
            await _process_purchase(row["_id"])
            recovered += 1
        except Exception as exc:
            import logging
            retry = await defer_operation_retry(row["_id"], exc)
            if retry:
                logging.getLogger("nova.club").warning(
                    "Nova Club recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    row.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    return recovered
