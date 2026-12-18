"""Artist registry, kept separate from uploader identity and card records."""

from __future__ import annotations

from core.db import db
from core.timeutils import utcnow


async def register_artist(user_id: int, name: str | None, added_by: int) -> dict:
    user_id = int(user_id)
    clean_name = " ".join(str(name or "").split()).strip()
    if not clean_name:
        user = await db.users.find_one({"user_id": user_id}, {"first_name": 1})
        clean_name = str((user or {}).get("first_name") or "").strip()
    if not clean_name:
        raise ValueError("Artist name is empty and the user's first name is not stored.")
    now = utcnow()
    await db.artists.update_one(
        {"user_id": user_id},
        {
            "$set": {"name": clean_name, "updated_at": now, "updated_by": int(added_by)},
            "$setOnInsert": {"user_id": user_id, "created_at": now, "added_by": int(added_by)},
        },
        upsert=True,
    )
    return await db.artists.find_one({"user_id": user_id})


async def get_artist(user_id: int) -> dict | None:
    return await db.artists.find_one({"user_id": int(user_id)})


async def artist_name(user_id: int) -> str | None:
    doc = await get_artist(user_id)
    return str(doc.get("name") or "").strip() if doc else None


async def backfill_artists() -> int:
    """Import legacy card-level artist snapshots into the dedicated registry."""
    migrated = 0
    ids = await db.characters.distinct("artist_id")
    for raw_id in ids:
        try:
            user_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if user_id <= 0 or await db.artists.find_one({"user_id": user_id}, {"_id": 1}):
            continue
        card = await db.characters.find_one(
            {"artist_id": user_id, "artist_name": {"$nin": [None, ""]}},
            {"artist_name": 1, "created_at": 1},
            sort=[("created_at", -1)],
        )
        name = str((card or {}).get("artist_name") or "").strip()
        if not name:
            user = await db.users.find_one({"user_id": user_id}, {"first_name": 1})
            name = str((user or {}).get("first_name") or "").strip()
        if not name:
            continue
        now = utcnow()
        await db.artists.update_one(
            {"user_id": user_id},
            {"$setOnInsert": {
                "user_id": user_id,
                "name": name,
                "created_at": now,
                "updated_at": now,
                "added_by": 0,
                "migration": "legacy_card_artist",
            }},
            upsert=True,
        )
        migrated += 1
    return migrated
