"""اتصال موتور به MongoDB Atlas و ایندکس‌ها."""

from __future__ import annotations

import logging

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import OperationFailure

import config
from core.timeutils import utcnow

log = logging.getLogger("bot.db")


class Database:
    def __init__(self) -> None:
        self.client = None
        self.db = None

    def bind(self, client, database) -> None:
        self.client = client
        self.db = database

    def __getattr__(self, name: str):
        if name in {"client", "db"}:
            raise AttributeError(name)
        if self.db is None:
            raise RuntimeError("Database is not connected.")
        return self.db[name]


db = Database()


async def connect() -> None:
    from motor.motor_asyncio import AsyncIOMotorClient

    if not config.MONGO_URI:
        raise RuntimeError("MONGO_URI is empty. Fill it in config.py.")
    client = AsyncIOMotorClient(
        config.MONGO_URI,
        tz_aware=True,
        tzinfo=__import__("datetime").timezone.utc,
        serverSelectionTimeoutMS=12_000,
    )
    await client.admin.command("ping")
    db.bind(client, client[config.MONGO_DB_NAME])
    log.info("MongoDB connected, database=%s", config.MONGO_DB_NAME)


async def close() -> None:
    if db.client is not None:
        db.client.close()


async def next_seq(name: str) -> int:
    doc = await db.counters.find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


async def bump_seq_at_least(name: str, value: int) -> None:
    await db.counters.update_one(
        {"_id": name},
        {"$max": {"seq": int(value)}},
        upsert=True,
    )


async def ensure_indexes() -> None:
    await db.users.create_index("user_id", unique=True)
    await db.users.create_index("harem")
    await db.users.create_index([("value_mid", DESCENDING)])
    await db.users.create_index([("card_count", DESCENDING)])
    await db.users.create_index([("last_reset_date", ASCENDING), ("today_gathers", DESCENDING)])
    await db.users.create_index("started")

    await db.characters.create_index("character_id", unique=True)
    await db.characters.create_index("name_lower")
    await db.characters.create_index("rarity_id")
    await db.characters.create_index([("rarity_id", ASCENDING), ("total_gathers", ASCENDING)])
    await db.characters.create_index("collection_id")
    await db.characters.create_index("event_id")
    await db.characters.create_index("media_hash")

    await db.collections.create_index("collection_id", unique=True)
    await db.collections.create_index("name_lower", unique=True)
    await db.events.create_index("event_id", unique=True)
    await db.events.create_index("name_lower", unique=True)
    await db.rarities.create_index("rarity_id", unique=True)
    await db.rarities.create_index("name_lower", unique=True)
    await db.rarities.create_index("order")

    await db.current_drops.create_index("chat_id", unique=True)
    await db.chats.create_index("chat_id", unique=True)
    await db.admins.create_index("user_id", unique=True)
    await db.artists.create_index("user_id", unique=True)
    await db.admin_logs.create_index([("admin_id", ASCENDING), ("action", ASCENDING), ("at", DESCENDING)])
    await db.pendings.create_index("token", unique=True)
    await db.pendings.create_index([("status", ASCENDING), ("expires_at", ASCENDING)])
    await db.pendings.create_index([("from_id", ASCENDING), ("status", ASCENDING)])
    await db.pendings.create_index([("to_id", ASCENDING), ("status", ASCENDING)])
    await db.group_daily.create_index([("chat_id", ASCENDING), ("date", ASCENDING)], unique=True)
    await db.group_daily.create_index([("date", ASCENDING), ("drops", DESCENDING)])
    log.info("indexes ready")


async def ping_ms() -> float:
    import time

    start = time.perf_counter()
    await db.client.admin.command("ping")
    return (time.perf_counter() - start) * 1000


async def data_size_bytes() -> int:
    try:
        stats = await db.db.command("dbstats")
    except OperationFailure:
        return 0
    return int(stats.get("dataSize") or 0)


def stamp() -> dict:
    return {"at": utcnow()}
