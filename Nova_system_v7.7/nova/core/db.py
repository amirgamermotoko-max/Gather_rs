from __future__ import annotations
import logging
from pymongo import AsyncMongoClient, ASCENDING, DESCENDING
from pymongo.errors import OperationFailure
from bson.decimal128 import Decimal128
from datetime import datetime, timezone
import config

log = logging.getLogger("nova.db")
client: AsyncMongoClient | None = None
game_db = None
nova_db = None

async def connect() -> None:
    global client, game_db, nova_db
    if not config.MONGO_URI:
        raise RuntimeError("MONGO_URI is empty. Configure the MongoDB Atlas connection string.")
    client = AsyncMongoClient(config.MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=15000, retryWrites=True)
    await client.admin.command("ping")
    if config.GAME_DB_NAME == config.NOVA_DB_NAME:
        raise RuntimeError("GAME_DB_NAME and NOVA_DB_NAME must be different databases")
    game_db = client[config.GAME_DB_NAME]
    nova_db = client[config.NOVA_DB_NAME]
    await ensure_indexes()
    log.info("Connected: shared DB=%s, Nova DB=%s", config.GAME_DB_NAME, config.NOVA_DB_NAME)

async def close() -> None:
    global client
    if client is not None:
        await client.close()
        client = None

def users(): return game_db["users"]
def characters(): return game_db["characters"]
def collections(): return game_db["collections"]
def current_drops(): return game_db["current_drops"]
def rarities(): return game_db["rarities"]
def wallets_ledger(): return nova_db["wallet_transactions"]
def admin_access(): return nova_db["admin_access"]
def admin_logs(): return nova_db["admin_logs"]
def admin_wizards(): return nova_db["admin_wizards"]
def settings(): return nova_db["settings"]
def treasury(): return nova_db["treasury"]
def marketplace(): return nova_db["marketplace_listings"]
def auctions(): return nova_db["auction_listings"]
def airdrops(): return nova_db["airdrops"]
def airdrop_claims(): return nova_db["airdrop_claims"]
def daily_claims(): return nova_db["daily_claims"]
def pending_ops(): return nova_db["pending_ops"]
def idempotency(): return nova_db["idempotency"]
def leaderboard_cache(): return nova_db["leaderboard_cache"]
def log_outbox(): return nova_db["log_outbox"]
def lootbox_free_campaigns(): return nova_db["lootbox_free_campaigns"]
def lootbox_free_claims(): return nova_db["lootbox_free_claims"]
def mines_games(): return nova_db["mines_games"]
def slot_games(): return nova_db["slot_games"]
def club_login_claims(): return nova_db["club_login_claims"]

async def ensure_indexes() -> None:
    # Shared users collection: only index the Nova subdocument; no schema replacement.
    await game_db["users"].create_index([("user_id", ASCENDING)], unique=True)
    await game_db["users"].create_index([("nova.wallet_address", ASCENDING)], unique=True, partialFilterExpression={"nova.wallet_address": {"$type": "string"}})
    await game_db["users"].create_index([("nova.balance", DESCENDING)])
    await game_db["characters"].create_index([("character_id", ASCENDING)], unique=True)
    await game_db["rarities"].create_index([("order", ASCENDING)])

    await nova_db["admin_access"].create_index([("user_id", ASCENDING)], unique=True)
    await nova_db["admin_logs"].create_index([("admin_id", ASCENDING), ("created_at", DESCENDING)])
    await nova_db["admin_logs"].create_index([("created_at", ASCENDING)])
    await nova_db["admin_wizards"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["marketplace_listings"].create_index([("status", ASCENDING), ("expires_at", ASCENDING)])
    await nova_db["marketplace_listings"].create_index([("seller_id", ASCENDING), ("status", ASCENDING)])
    await nova_db["marketplace_listings"].create_index([("character_id", ASCENDING), ("status", ASCENDING)])
    await nova_db["auction_listings"].create_index([("status", ASCENDING), ("expires_at", ASCENDING)])
    await nova_db["auction_listings"].create_index([("seller_id", ASCENDING), ("status", ASCENDING)])
    await nova_db["auction_listings"].create_index([("character_id", ASCENDING), ("status", ASCENDING)])
    await nova_db["airdrop_claims"].create_index([("code", ASCENDING), ("user_id", ASCENDING)], unique=True)
    # daily_claims documents use the Telegram user ID as MongoDB's _id. An old
    # redundant unique index on the absent `user_id` field allowed only one
    # missing/null value and caused every other player's claim to fail with
    # E11000. Remove it on upgrade; _id already provides the required uniqueness.
    try:
        await nova_db["daily_claims"].drop_index("user_id_1")
    except OperationFailure as exc:
        # PyMongo exposes missing-index failures as OperationFailure (server
        # error code 27), not as a dedicated IndexNotFound exception class.
        # Ignore only that exact condition; authentication/network/permission
        # errors must still abort startup instead of being silently swallowed.
        if exc.code != 27:
            raise
    await nova_db["daily_claims"].create_index([("reset_at", ASCENDING)])
    await nova_db["pending_ops"].create_index([("status", ASCENDING), ("updated_at", ASCENDING)])
    await nova_db["wallet_transactions"].create_index([("expire_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["pending_ops"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["log_outbox"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["log_outbox"].create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await nova_db["idempotency"].create_index([("user_id", ASCENDING), ("key", ASCENDING)], unique=True)
    await nova_db["idempotency"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["leaderboard_cache"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await nova_db["lootbox_free_campaigns"].create_index([("created_at", DESCENDING)])
    await nova_db["lootbox_free_claims"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await nova_db["mines_games"].create_index([("user_id", ASCENDING), ("status", ASCENDING)])
    await nova_db["mines_games"].create_index([("created_at", DESCENDING)])
    await nova_db["slot_games"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await nova_db["club_login_claims"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    # Gather current_drops is queried read-only; its existing unique chat_id index
    # already narrows each lookup to the single active drop for that group.
    await nova_db["mines_games"].create_index([("active_user_id", ASCENDING)], unique=True, sparse=True)
    await nova_db["settings"].update_one({"_id": "global"}, {"$setOnInsert": {"values": config.DEFAULT_SETTINGS}}, upsert=True)
    await nova_db["treasury"].update_one({"_id": "main"}, {"$setOnInsert": {"address": None, "balance": Decimal128("0.00"), "burned_total": Decimal128("0.00"), "applied_ops": [], "created_at": datetime.now(timezone.utc)}}, upsert=True)
