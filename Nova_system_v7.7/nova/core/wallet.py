from __future__ import annotations
from datetime import datetime, timezone
from decimal import Decimal
from bson.decimal128 import Decimal128
from pymongo import ReturnDocument
from nova.core.db import users, treasury
from nova.core.money import amount, dec, mongo
import config

async def apply_wallet_delta(user_id: int, operation_id: str, delta: Decimal, *, require_available: bool = False) -> bool:
    delta = amount(delta)
    query = {"user_id": int(user_id), "nova.applied_ops": {"$ne": operation_id}}
    if require_available:
        query["nova.balance"] = {"$gte": mongo(abs(delta))}
    update = {"$inc": {"nova.balance": mongo(delta)}, "$push": {"nova.applied_ops": {"$each": [operation_id], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}}}
    result = await users().update_one(query, update)
    if result.modified_count == 1:
        return True
    existing = await users().find_one({"user_id": int(user_id), "nova.applied_ops": operation_id}, {"_id": 1})
    if existing:
        return True
    if not await users().find_one({"user_id": int(user_id)}, {"_id": 1}):
        raise ValueError("Player wallet not found")
    if require_available:
        raise ValueError("Insufficient available Nova balance")
    return False

async def reserve_wallet(user_id: int, operation_id: str, value: Decimal) -> bool:
    value = amount(value)
    query = {"user_id": int(user_id), "nova.applied_ops": {"$ne": operation_id}, "nova.balance": {"$gte": mongo(value)}}
    update = {"$inc": {"nova.balance": mongo(-value), "nova.locked_balance": mongo(value)}, "$push": {"nova.applied_ops": {"$each": [operation_id], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}}}
    result = await users().update_one(query, update)
    if result.modified_count == 1:
        return True
    if await users().find_one({"user_id": int(user_id), "nova.applied_ops": operation_id}, {"_id": 1}):
        return True
    if not await users().find_one({"user_id": int(user_id)}, {"_id": 1}):
        raise ValueError("Player wallet not found")
    raise ValueError("Insufficient available Nova balance")

async def release_wallet(user_id: int, operation_id: str, value: Decimal) -> bool:
    value = amount(value)
    query = {"user_id": int(user_id), "nova.applied_ops": {"$ne": operation_id}, "nova.locked_balance": {"$gte": mongo(value)}}
    update = {"$inc": {"nova.balance": mongo(value), "nova.locked_balance": mongo(-value)}, "$push": {"nova.applied_ops": {"$each": [operation_id], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}}}
    result = await users().update_one(query, update)
    if result.modified_count == 1:
        return True
    if await users().find_one({"user_id": int(user_id), "nova.applied_ops": operation_id}, {"_id": 1}):
        return True
    if not await users().find_one({"user_id": int(user_id)}, {"_id": 1}):
        raise ValueError("Player wallet not found")
    raise RuntimeError("Locked Nova balance is inconsistent; manual review is required")

async def consume_locked(user_id: int, operation_id: str, value: Decimal) -> bool:
    value = amount(value)
    query = {"user_id": int(user_id), "nova.applied_ops": {"$ne": operation_id}, "nova.locked_balance": {"$gte": mongo(value)}}
    update = {"$inc": {"nova.locked_balance": mongo(-value)}, "$push": {"nova.applied_ops": {"$each": [operation_id], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}}}
    result = await users().update_one(query, update)
    if result.modified_count == 1:
        return True
    if await users().find_one({"user_id": int(user_id), "nova.applied_ops": operation_id}, {"_id": 1}):
        return True
    if not await users().find_one({"user_id": int(user_id)}, {"_id": 1}):
        raise ValueError("Player wallet not found")
    raise RuntimeError("Locked Nova balance is inconsistent; manual review is required")

async def change_treasury(operation_id: str, delta: Decimal, *, require_balance: bool = False) -> bool:
    delta = amount(delta)
    query = {"_id": "main", "applied_ops": {"$ne": operation_id}}
    if require_balance:
        query["balance"] = {"$gte": mongo(abs(delta))}
    update = {"$inc": {"balance": mongo(delta)}, "$push": {"applied_ops": {"$each": [operation_id], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}}}
    result = await treasury().update_one(query, update)
    if result.modified_count == 1:
        return True
    existing = await treasury().find_one({"_id": "main", "applied_ops": operation_id}, {"_id": 1})
    if existing:
        return True
    if require_balance:
        raise ValueError("Nova Treasury has insufficient balance")
    return False

async def add_recent_transaction(user_id: int, item: dict, marker: str | None = None) -> bool:
    """Append a user-visible recent item once; long history lives in Telegram logs."""
    update = {"$push": {"nova.recent_transactions": {"$each": [item], "$slice": -config.RECENT_TRANSACTION_LIMIT}}}
    query = {"user_id": int(user_id)}
    if marker:
        query["nova.recent_transaction_ids"] = {"$ne": marker}
        update["$push"]["nova.recent_transaction_ids"] = {"$each": [marker], "$slice": -config.APPLIED_OPERATION_MARKER_LIMIT}
    result = await users().update_one(query, update)
    if result.modified_count == 1:
        return True
    if marker and await users().find_one({"user_id": int(user_id), "nova.recent_transaction_ids": marker}, {"_id": 1}):
        return False
    if not await users().find_one({"user_id": int(user_id)}, {"_id": 1}):
        raise ValueError("Player wallet not found")
    return False

def wallet_snapshot_from_doc(doc: dict) -> dict:
    if not doc or not doc.get("nova"):
        raise ValueError("Nova wallet is not initialized")
    nova = doc["nova"]
    return {
        "wallet_address": nova.get("wallet_address"),
        "balance": str(dec(nova.get("balance"))),
        "locked_balance": str(dec(nova.get("locked_balance"))),
        "recent_transactions": nova.get("recent_transactions") or [],
        "display_name": doc.get("display_name") or doc.get("first_name") or "Player",
        "username": doc.get("username"),
        "card_count": len(doc.get("harem") or []) + len(doc.get("nova_locked_cards") or []),
    }

async def wallet_snapshot(user_id: int) -> dict:
    doc = await users().find_one({"user_id": int(user_id)}, {"nova": 1, "display_name": 1, "first_name": 1, "username": 1, "harem": 1, "nova_locked_cards": 1})
    return wallet_snapshot_from_doc(doc or {})

async def treasury_snapshot() -> dict:
    doc = await treasury().find_one({"_id": "main"}) or {}
    return {"address": doc.get("address"), "balance": str(dec(doc.get("balance")))}
