"""انتخاب وزن‌دار ریریتی و اجرای دراپ."""

from __future__ import annotations

import logging
import random
import time
from datetime import timedelta

import config
from core.catalog import catalog, locked_event_ids
from core.db import db
from core.formatting import drop_caption
from core.media import send_character
from core.users import bump_group_drop

log = logging.getLogger("bot.drop")
_empty_notice: dict[int, float] = {}


def weighted_rarity(pool: list[dict]) -> dict | None:
    total = sum(float(item.get("drop_rate") or 0) for item in pool)
    if total <= 0 or not pool:
        return None
    point = random.uniform(0, total)
    running = 0.0
    for item in pool:
        running += float(item.get("drop_rate") or 0)
        if running >= point:
            return item
    return pool[-1]


async def roll_character() -> dict | None:
    pool = [
        rarity
        for rarity in catalog.rarities.values()
        if not rarity.get("drop_locked") and float(rarity.get("drop_rate") or 0) > 0
    ]
    locked = locked_event_ids()
    while pool:
        rarity = weighted_rarity(pool)
        if rarity is None:
            return None
        match: dict = {"rarity_id": rarity["rarity_id"]}
        if locked:
            match["$or"] = [{"event_id": None}, {"event_id": {"$nin": locked}}]
        gather_limit = rarity.get("gather_limit")
        if gather_limit is not None:
            match["total_gathers"] = {"$lt": int(gather_limit)}
        found = await db.characters.aggregate([{"$match": match}, {"$sample": {"size": 1}}]).to_list(1)
        if found:
            return found[0]
        pool = [item for item in pool if item["rarity_id"] != rarity["rarity_id"]]
    return None


async def perform_drop(bot, chat, *, forced: dict | None = None, announce_empty: bool = True) -> dict | None:
    from services.group_guard import group_can_drop

    if not await group_can_drop(bot, chat):
        return None
    character = forced or await roll_character()
    if character is None:
        now = time.monotonic()
        if announce_empty and now - _empty_notice.get(chat.id, 0) > 600:
            _empty_notice[chat.id] = now
            await bot.send_message(
                chat.id,
                "🌫 <b>The sky stayed empty.</b>\n"
                "No rarity has an eligible card. Check locks, drop rates and gather limits.",
            )
        return None
    caption = drop_caption()
    sent = await send_character(bot, chat.id, character, caption)
    dropped_at = sent.date
    if dropped_at.tzinfo is None:
        from datetime import timezone

        dropped_at = dropped_at.replace(tzinfo=timezone.utc)
    await db.current_drops.replace_one(
        {"chat_id": chat.id},
        {
            "chat_id": chat.id,
            "character_id": int(character["character_id"]),
            "name": character["name"],
            "parts": character.get("parts") or [],
            "message_id": sent.message_id,
            "dropped_at": dropped_at,
            "expires_at": dropped_at + timedelta(seconds=config.DROP_EXPIRE_SECONDS),
            "gathered_by": None,
            "gathered_name": None,
            "gathered_at": None,
        },
        upsert=True,
    )
    await bump_group_drop(chat.id, getattr(chat, "title", None), getattr(chat, "username", None))
    log.info("drop chat=%s character=%s", chat.id, character["character_id"])
    return character
