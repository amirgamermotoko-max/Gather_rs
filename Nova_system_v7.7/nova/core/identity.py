from __future__ import annotations
import secrets
from datetime import datetime, timezone
from bson.decimal128 import Decimal128
from pymongo.errors import DuplicateKeyError
from nova.core.db import users

_BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def new_wallet_address() -> str:
    """Return a fixed 32-character Nova address: ``nova_`` + 27 Base58 chars."""
    return "nova_" + "".join(secrets.choice(_BASE58) for _ in range(27))

async def ensure_wallet_for_user(user_id: int) -> dict:
    """Ensure Nova fields in-place without replacing Gather's shared user record."""
    user_id = int(user_id)
    now = datetime.now(timezone.utc)
    current = await users().find_one({"user_id": user_id}, {"nova.wallet_address": 1})
    if not current:
        raise ValueError("Player was not found in the Game Bot database")
    address = ((current.get("nova") or {}).get("wallet_address"))
    if not address:
        address = new_wallet_address()
        try:
            await users().update_one(
                {"user_id": user_id, "$or": [
                    {"nova.wallet_address": {"$exists": False}},
                    {"nova.wallet_address": None},
                    {"nova.wallet_address": ""},
                ]},
                {"$set": {"nova.wallet_address": address}},
            )
        except DuplicateKeyError:
            # Extremely unlikely address collision; a new one is generated below.
            address = None
        if not address:
            latest = await users().find_one({"user_id": user_id}, {"nova.wallet_address": 1})
            address = ((latest or {}).get("nova") or {}).get("wallet_address")
            if not address:
                return await ensure_wallet_for_user(user_id)

    # A single aggregation update initializes missing wallet fields atomically,
    # preserving every unrelated field in Gather's document and Nova metadata.
    await users().update_one({"user_id": user_id}, [{"$set": {
        "nova.wallet_address": {"$ifNull": ["$nova.wallet_address", address]},
        "nova.balance": {"$ifNull": ["$nova.balance", Decimal128("0.00")]},
        "nova.locked_balance": {"$ifNull": ["$nova.locked_balance", Decimal128("0.00")]},
        "nova.cashback_balance": {"$ifNull": ["$nova.cashback_balance", Decimal128("0.00")]},
        "nova.applied_ops": {"$ifNull": ["$nova.applied_ops", []]},
        "nova.card_ops": {"$ifNull": ["$nova.card_ops", []]},
        "nova.recent_transactions": {"$ifNull": ["$nova.recent_transactions", []]},
        "nova.recent_transaction_ids": {"$ifNull": ["$nova.recent_transaction_ids", []]},
        "nova.created_at": {"$ifNull": ["$nova.created_at", now]},
    }}])
    result = await users().find_one({"user_id": user_id})
    if result and (result.get("nova") or {}).get("wallet_address"):
        return result
    raise RuntimeError("Could not safely initialize a unique Nova wallet")

async def ensure_player(tg_user: dict) -> dict:
    user_id = int(tg_user["id"])
    now = datetime.now(timezone.utc)
    identity = {
        "first_name": tg_user.get("first_name") or "Player",
        "last_name": tg_user.get("last_name"),
        "username": tg_user.get("username"),
    }
    display = " ".join(x for x in [identity["first_name"], identity["last_name"]] if x).strip()
    # If the main Game Bot has already created this player, this update changes
    # nothing except creating the minimum compatible document when absent.
    await users().update_one({"user_id": user_id}, {"$setOnInsert": {
        "user_id": user_id, "first_name": identity["first_name"], "last_name": identity["last_name"],
        "display_name": display, "username": identity["username"], "harem": [], "favs": [],
        "ban": None, "card_count": 0, "created_at": now, "started": True,
    }}, upsert=True)
    # ensure_wallet_for_user returns the initialized document, so no second
    # identity read is needed on /start and /nova.
    user = await ensure_wallet_for_user(user_id)
    photo_url = tg_user.get("photo_url")
    if isinstance(photo_url, str) and photo_url.startswith("https://"):
        await users().update_one({"user_id": user_id}, {"$set": {"nova.photo_url": photo_url[:500]}})
    return {key: user.get(key) for key in ("user_id", "first_name", "last_name", "display_name", "username", "ban", "nova")}
