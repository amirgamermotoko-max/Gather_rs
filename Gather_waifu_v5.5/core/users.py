"""بازیکن‌ها، بن، آمار هارم و ریست تنبل سقف روزانه."""

from __future__ import annotations

import logging
from collections import Counter

import config
from core import memory
from core.catalog import catalog
from core.db import db
from core.rules import estimated_price_for, price_for
from core.timeutils import ban_is_active, today_utc, utcnow

log = logging.getLogger("bot.users")


def fresh_user(user_id: int, first_name: str, username: str | None, last_name: str | None = None) -> dict:
    now = utcnow()
    return {
        "user_id": int(user_id),
        "first_name": first_name or "Player",
        "last_name": last_name,
        "display_name": " ".join(part for part in (first_name or "Player", last_name or "") if part).strip(),
        "username": username,
        "harem": [],
        "favs": [],
        "sort": {"mode": "recent", "rarities": [], "query": None},
        "daily_gathers": 0,
        "today_gathers": 0,
        "last_reset_date": today_utc(),
        "catch_count": 0,
        "ban": None,
        "ban_history": [],
        "gather_speeds": [],
        "card_count": 0,
        "unique_count": 0,
        "value_mid": 0,
        "value_max": 0,
        "started": False,
        "created_at": now,
        "last_seen": now,
    }


async def ensure_user(tg_user, started: bool | None = None) -> dict:
    now = utcnow()
    insert = fresh_user(tg_user.id, tg_user.first_name or "Player", tg_user.username, getattr(tg_user, "last_name", None))
    # Mongo rejects the same path in both $set and $setOnInsert.
    for key in ("first_name", "last_name", "display_name", "username", "last_seen"):
        insert.pop(key, None)
    updates = {
        "first_name": tg_user.first_name or "Player",
        "last_name": getattr(tg_user, "last_name", None),
        "display_name": " ".join(part for part in ((tg_user.first_name or "Player"), (getattr(tg_user, "last_name", None) or "")) if part).strip(),
        "username": tg_user.username,
        "last_seen": now,
    }
    if started is True:
        insert.pop("started", None)
        updates["started"] = True
    await db.users.update_one(
        {"user_id": tg_user.id},
        {"$setOnInsert": insert, "$set": updates},
        upsert=True,
    )
    return await db.users.find_one({"user_id": tg_user.id})


async def ensure_user_id(user_id: int, first_name: str = "Player", username: str | None = None, last_name: str | None = None) -> dict:
    class _Stub:
        pass

    stub = _Stub()
    stub.id = int(user_id)
    stub.first_name = first_name
    stub.username = username
    stub.last_name = last_name
    return await ensure_user(stub)


async def sync_user_identity(tg_user, *, force: bool = False) -> None:
    """Refresh a known player's Telegram name without creating a user record per chat message."""
    import time

    from core import memory

    user_id = int(tg_user.id)
    now_mono = time.monotonic()
    previous = memory.identity_sync.get(user_id, 0.0)
    # Refresh often enough that renamed players are not shown with stale names,
    # while avoiding a Mongo write for every message/callback.
    if not force and now_mono - previous < 45:
        return
    # Keep the in-memory throttle bounded on large public bots.
    if len(memory.identity_sync) > 20000:
        cutoff = now_mono - 3600
        for cached_id, stamped_at in list(memory.identity_sync.items()):
            if stamped_at < cutoff:
                memory.identity_sync.pop(cached_id, None)
        if len(memory.identity_sync) > 20000:
            memory.identity_sync.clear()
    first_name = getattr(tg_user, "first_name", None) or "Player"
    last_name = getattr(tg_user, "last_name", None)
    display_name = " ".join(part for part in (first_name, last_name or "") if part).strip()
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {
            "first_name": first_name,
            "last_name": last_name,
            "display_name": display_name,
            "username": getattr(tg_user, "username", None),
            "last_seen": utcnow(),
        }},
    )
    memory.identity_sync[user_id] = now_mono
    admin = memory.admins.get(user_id)
    if admin:
        identity = {
            "first_name": first_name,
            "last_name": last_name,
            "display_name": display_name,
            "username": getattr(tg_user, "username", None),
        }
        await db.admins.update_one({"user_id": user_id}, {"$set": identity})
        admin.update(identity)


async def lazy_reset(user: dict) -> dict:
    today = today_utc()
    if user.get("last_reset_date") == today:
        return user
    await db.users.update_one(
        {"user_id": user["user_id"], "last_reset_date": {"$ne": today}},
        {"$set": {"last_reset_date": today, "daily_gathers": 0, "today_gathers": 0}},
    )
    user["last_reset_date"] = today
    user["daily_gathers"] = 0
    user["today_gathers"] = 0
    return user


def banned(user_id: int) -> tuple[bool, str | None]:
    from core.timeutils import ban_remaining_text

    ban = memory.bans.get(int(user_id))
    if not ban:
        return False, None
    if ban_is_active(ban):
        return True, ban_remaining_text(ban)
    memory.bans.pop(int(user_id), None)
    return False, None


async def ban_notice(user_id: int) -> str:
    """Build a detailed restriction notice for the banned actor."""
    from core.formatting import esc, panel_title, user_link
    from core.timeutils import ban_remaining_text

    uid = int(user_id)
    ban = memory.bans.get(uid)
    if not ban:
        user = await db.users.find_one({"user_id": uid}, {"ban": 1})
        ban = (user or {}).get("ban")
        if ban and ban_is_active(ban):
            memory.remember_ban(uid, ban)
    if not ban or not ban_is_active(ban):
        memory.bans.pop(uid, None)
        return "⛔ This action is unavailable."

    remaining = ban_remaining_text(ban) or "expired"
    if int(ban.get("by") or 0) == 0:
        issuer = "Automatic anti-spam system"
    else:
        issuer_id = int(ban["by"])
        issuer_doc = await db.users.find_one(
            {"user_id": issuer_id},
            {"first_name": 1, "last_name": 1, "display_name": 1},
        )
        issuer_name = (issuer_doc or {}).get("display_name") or " ".join(
            part for part in (
                (issuer_doc or {}).get("first_name") or "",
                (issuer_doc or {}).get("last_name") or "",
            ) if part
        ) or str(issuer_id)
        issuer = user_link(issuer_id, issuer_name)

    duration = "Permanent" if remaining == "permanent" else remaining
    reason = esc(ban.get("reason") or "No reason provided")
    return (
        f"{panel_title('ACTION RESTRICTED', '⛔')}\n"
        f"├─ Remaining ban time: <b>{esc(duration)}</b>\n"
        f"├─ Reason: {reason}\n"
        f"├─ Banned by: {issuer}\n"
        "╰─ You can use this action again after the restriction expires or is lifted."
    )


async def apply_ban(
    user_id: int,
    *,
    permanent: bool,
    until,
    reason: str,
    by: int,
    source: str,
    force: bool = True,
) -> bool:
    current = memory.bans.get(int(user_id))
    if current and ban_is_active(current) and not force:
        if current.get("permanent"):
            return False
        current_until = current.get("until")
        if until is not None and current_until and current_until >= until:
            return False
    now = utcnow()
    ban = {
        "permanent": permanent,
        "until": None if permanent else until,
        "reason": reason or "—",
        "by": by,
        "at": now,
        "source": source,
    }
    history = {**ban, "action": "ban"}
    await ensure_user_id(user_id)
    await db.users.update_one(
        {"user_id": int(user_id)},
        {
            "$set": {"ban": ban},
            "$push": {"ban_history": {"$each": [history], "$slice": -50}},
        },
    )
    memory.remember_ban(user_id, ban)
    return True


async def clear_ban(user_id: int, by: int, note: str = "unban") -> bool:
    user = await db.users.find_one({"user_id": int(user_id)}, {"ban": 1})
    if not user or not user.get("ban"):
        memory.bans.pop(int(user_id), None)
        return False
    history = {"action": "unban", "by": by, "at": utcnow(), "reason": note, "previous": user.get("ban")}
    await db.users.update_one(
        {"user_id": int(user_id)},
        {"$set": {"ban": None}, "$push": {"ban_history": {"$each": [history], "$slice": -50}}},
    )
    memory.bans.pop(int(user_id), None)
    return True


async def fetch_characters(ids: list[int]) -> dict[int, dict]:
    unique = list({int(item) for item in ids})
    found: dict[int, dict] = {}
    for offset in range(0, len(unique), 4000):
        chunk = unique[offset : offset + 4000]
        if not chunk:
            continue
        async for doc in db.characters.find({"character_id": {"$in": chunk}}):
            found[int(doc["character_id"])] = doc
    return found


async def refresh_user_stats(user_id: int) -> dict:
    user = await db.users.find_one({"user_id": int(user_id)}, {"harem": 1})
    harem = list((user or {}).get("harem") or [])
    counts = Counter(harem)
    chars = await fetch_characters(list(counts))
    mid = 0
    high = 0
    for character_id, copies in counts.items():
        character = chars.get(character_id)
        if not character:
            continue
        rarity = catalog.rarities.get(character.get("rarity_id"))
        if not rarity:
            continue
        gathers = int(character.get("total_gathers") or 0)
        _, top = price_for(rarity.get("price_brackets"), gathers)
        estimate = estimated_price_for(rarity.get("price_brackets"), gathers)
        if estimate is None:
            continue
        mid += estimate * copies
        high += top * copies
    payload = {
        "card_count": len(harem),
        "unique_count": len(counts),
        "value_mid": int(mid),
        "value_max": int(high),
    }
    await db.users.update_one({"user_id": int(user_id)}, {"$set": payload})
    return payload


async def rank_for(value_mid: int, card_count: int) -> int:
    if card_count <= 0:
        return 0
    higher = await db.users.count_documents({"card_count": {"$gt": 0}, "value_mid": {"$gt": value_mid}})
    return int(higher) + 1


async def consume_daily(user_id: int) -> bool:
    today = today_utc()
    result = await db.users.update_one(
        {
            "user_id": int(user_id),
            "last_reset_date": today,
            "daily_gathers": {"$lt": config.GATHER_DAILY_LIMIT},
        },
        {"$inc": {"daily_gathers": 1, "today_gathers": 1, "catch_count": 1}},
    )
    return result.modified_count == 1


async def push_speed(user_id: int, entry: dict) -> None:
    await db.users.update_one(
        {"user_id": int(user_id)},
        {"$push": {"gather_speeds": {"$each": [entry], "$slice": -config.GATHER_SPEED_HISTORY}}},
    )


async def open_pending(kind: str, user_id: int, roles: tuple[str, ...] = ("from", "to")) -> dict | None:
    now = utcnow()
    clauses = []
    if "from" in roles:
        clauses.append({"from_id": int(user_id)})
    if "to" in roles:
        clauses.append({"to_id": int(user_id)})
    if not clauses:
        return None
    return await db.pendings.find_one(
        {"kind": kind, "status": "pending", "expires_at": {"$gt": now}, "$or": clauses}
    )


async def bump_group_drop(chat_id: int, title: str | None, username: str | None) -> None:
    today = today_utc()
    await db.group_daily.update_one(
        {"chat_id": int(chat_id), "date": today},
        {
            "$inc": {"drops": 1},
            "$set": {"title": title or str(chat_id), "username": username},
            "$setOnInsert": {"caught": 0, "gatherers": {}},
        },
        upsert=True,
    )


async def bump_group_gather(chat_id: int, user_id: int, title: str | None, username: str | None) -> None:
    today = today_utc()
    await db.group_daily.update_one(
        {"chat_id": int(chat_id), "date": today},
        {
            "$inc": {"caught": 1, f"gatherers.{int(user_id)}": 1},
            "$set": {"title": title or str(chat_id), "username": username},
        },
        upsert=True,
    )


_ = log
