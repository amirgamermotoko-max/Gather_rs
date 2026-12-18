from __future__ import annotations

import random

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from core.catalog import catalog, rarities_sorted
from core.db import db
from core.formatting import badge, clip, profile_text, progress_bar, smallcaps
from core.media import send_character
from core.users import ensure_user, fetch_characters, rank_for, refresh_user_stats
from services.cards import decorate

router = Router(name="mystats")


def _rows(user: dict, chars: dict[int, dict]) -> list[str]:
    copies: dict[int, int] = {}
    unique: dict[int, int] = {}
    seen: set[int] = set()
    for character_id in user.get("harem") or []:
        character = chars.get(character_id)
        if not character:
            continue
        rarity_id = character.get("rarity_id")
        copies[rarity_id] = copies.get(rarity_id, 0) + 1
        if character_id not in seen:
            seen.add(character_id)
            unique[rarity_id] = unique.get(rarity_id, 0) + 1
    lines = []
    for rarity in rarities_sorted():
        rid = rarity["rarity_id"]
        owned = copies.get(rid, 0)
        have = unique.get(rid, 0)
        total = catalog.rarity_counts.get(rid, 0)
        extra = f"  ·  ×{owned}" if owned != have else ""
        lines.append(
            f"├─ {badge(rarity)} <b>{smallcaps(rarity['name'])}</b>  {have}/{total}{extra}  {progress_bar(have, total)}"
        )
    return lines


async def _showcase(user: dict, chars: dict[int, dict]):
    owned = [cid for cid in dict.fromkeys(user.get("harem") or []) if cid in chars]
    favs = [cid for cid in (user.get("favs") or []) if cid in owned]
    pool = favs or owned
    if not pool:
        return None
    return decorate(chars[random.choice(pool)])


@router.message(Command("mystats"))
async def mystats(message: Message) -> None:
    user = await ensure_user(message.from_user)
    stats = await refresh_user_stats(user["user_id"])
    user.update(stats)
    fresh = await db.users.find_one({"user_id": user["user_id"]})
    chars = await fetch_characters(list(fresh.get("harem") or []))
    rank = await rank_for(int(fresh.get("value_mid") or 0), int(fresh.get("card_count") or 0))
    text = clip(profile_text(fresh, _rows(fresh, chars), rank), 1024)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="♡ Open harem",
                    switch_inline_query_current_chat=f"{fresh['user_id']} ",
                )
            ]
        ]
    )
    showcase = await _showcase(fresh, chars)
    if showcase and showcase.get("file_id"):
        await send_character(message.bot, message.chat.id, showcase, text, reply_markup=keyboard, reply_to=message.message_id)
        return
    await message.reply(text, reply_markup=keyboard)
