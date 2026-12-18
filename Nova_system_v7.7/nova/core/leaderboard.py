from __future__ import annotations
from datetime import datetime, timezone, timedelta
from nova.core.db import users, wallets_ledger, leaderboard_cache
from nova.core.time import utcnow

CACHE_SECONDS = 600
LEADERBOARD_LIMIT = 20

async def get_leaderboard(kind: str, force: bool = False) -> dict:
    if kind not in {"wealth", "transfers", "cards"}:
        raise ValueError("Unknown leaderboard type")
    cache_key = f"{kind}:top20"
    cache = await leaderboard_cache().find_one({"_id": cache_key, "expires_at": {"$gt": utcnow()}})
    if cache and not force:
        return {"kind": kind, "items": cache.get("items", [])[:LEADERBOARD_LIMIT], "cached": True, "updated_at": cache.get("updated_at").isoformat()}
    if kind == "wealth":
        pipeline = [
            {"$match": {"nova.wallet_address": {"$exists": True}}},
            {"$project": {"user_id": 1, "display_name": 1, "first_name": 1, "username": 1,
                "value": {"$add": [{"$ifNull": ["$nova.balance", 0]}, {"$ifNull": ["$nova.locked_balance", 0]}]},
                "cards": {"$add": [{"$size": {"$ifNull": ["$harem", []]}}, {"$size": {"$ifNull": ["$nova_locked_cards", []]}}]}}},
            {"$sort": {"value": -1, "user_id": 1}}, {"$limit": LEADERBOARD_LIMIT},
        ]
        rows = await (await users().aggregate(pipeline)).to_list(length=LEADERBOARD_LIMIT)
        items = [{"user_id": int(x["user_id"]), "name": x.get("display_name") or x.get("first_name") or "Player", "value": str(x["value"].to_decimal() if hasattr(x["value"], "to_decimal") else x["value"]), "cards": int(x.get("cards", 0))} for x in rows]
    elif kind == "cards":
        # Match the Game Bot's ordinary harem leaderboard, including players
        # who have not opened Nova yet. Escrowed cards remain in the count.
        pipeline = [
            {"$project": {"user_id": 1, "display_name": 1, "first_name": 1,
                "value": {"$add": [{"$size": {"$ifNull": ["$harem", []]}}, {"$size": {"$ifNull": ["$nova_locked_cards", []]}}]}}},
            {"$sort": {"value": -1, "user_id": 1}}, {"$limit": LEADERBOARD_LIMIT},
        ]
        rows = await (await users().aggregate(pipeline)).to_list(length=LEADERBOARD_LIMIT)
        items = [{"user_id": int(x["user_id"]), "name": x.get("display_name") or x.get("first_name") or "Player", "value": int(x["value"])} for x in rows]
    else:
        start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        pipeline = [
            {"$match": {"kind": "transfer", "created_at": {"$gte": start}}},
            {"$group": {"_id": "$from_id", "value": {"$sum": "$amount"}}},
            {"$sort": {"value": -1}}, {"$limit": LEADERBOARD_LIMIT},
        ]
        rows = await (await wallets_ledger().aggregate(pipeline)).to_list(length=LEADERBOARD_LIMIT)
        ids = [int(x["_id"]) for x in rows if x.get("_id") is not None]
        identities = await users().find({"user_id": {"$in": ids}}, {"user_id": 1, "display_name": 1, "first_name": 1}).to_list(length=LEADERBOARD_LIMIT)
        names = {int(x["user_id"]): x.get("display_name") or x.get("first_name") or "Player" for x in identities}
        items = [{"user_id": int(x["_id"]), "name": names.get(int(x["_id"]), "Player"), "value": str(x["value"].to_decimal() if hasattr(x["value"], "to_decimal") else x["value"])} for x in rows]
    updated = utcnow()
    await leaderboard_cache().update_one({"_id": cache_key}, {"$set": {"items": items, "updated_at": updated, "expires_at": updated + timedelta(seconds=CACHE_SECONDS)}}, upsert=True)
    return {"kind": kind, "items": items, "cached": False, "updated_at": updated.isoformat()}
