"""حذف و ریست. این مسیرها کندند و فقط مالک صداشان می‌زند."""

from __future__ import annotations

import logging

import config
from core.catalog import catalog, shift_collection_count, shift_rarity_count
from core.db import db
from core.users import refresh_user_stats
from core.thumbnails import delete_thumbnail

log = logging.getLogger("bot.maintenance")


async def strip_character(character_id: int, progress=None) -> dict:
    pipeline = [
        {"$match": {"harem": int(character_id)}},
        {
            "$project": {
                "user_id": 1,
                "n": {
                    "$size": {
                        "$filter": {
                            "input": "$harem",
                            "as": "card",
                            "cond": {"$eq": ["$$card", int(character_id)]},
                        }
                    }
                },
            }
        },
    ]
    rows = await db.users.aggregate(pipeline).to_list(None)
    user_ids = [row["user_id"] for row in rows]
    copies = sum(int(row["n"]) for row in rows)
    if user_ids:
        await db.users.update_many(
            {"user_id": {"$in": user_ids}},
            {"$pull": {"harem": int(character_id), "favs": int(character_id)}},
        )
    await db.characters.update_one({"character_id": int(character_id)}, {"$set": {"total_gathers": 0}})
    for index, user_id in enumerate(user_ids, start=1):
        await refresh_user_stats(user_id)
        if progress and index % 20 == 0:
            await progress(index, len(user_ids))
    return {"users": len(user_ids), "copies": copies}


async def delete_character(bot, character: dict, progress=None) -> dict:
    report = await strip_character(character["character_id"], progress)
    await db.characters.delete_one({"character_id": character["character_id"]})
    delete_thumbnail(
        character.get("thumbnail_path")
        or f"thumbnails/card_{int(character['character_id'])}.webp"
    )
    shift_collection_count(character.get("collection_id"), -1)
    shift_rarity_count(character.get("rarity_id"), -1)
    for chat_id, message_id in (
        (config.DATABASE_CHANNEL_ID, character.get("db_message_id")),
        (config.DATABASE_BACKUP_CHANNEL_ID, character.get("backup_message_id")),
    ):
        if chat_id and message_id:
            try:
                await bot.delete_message(chat_id, message_id)
            except Exception:
                log.info("archive message %s could not be deleted", message_id)
    return report


async def detach_event(event_id: int) -> int:
    result = await db.characters.update_many({"event_id": int(event_id)}, {"$set": {"event_id": None}})
    return int(result.modified_count)
