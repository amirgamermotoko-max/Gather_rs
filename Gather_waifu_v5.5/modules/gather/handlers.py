"""گرفتن دراپ. فقط یک برنده، با قفل اتمیک روی سند دراپ."""

from __future__ import annotations

import asyncio
import logging
import re

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from core.audit import channel_log
from core.db import db
from core.formatting import (
    gather_banned,
    gather_expired,
    gather_limit,
    gather_lost,
    gather_success,
    gather_wrong,
    rarity_line,
    badge,
    esc,
    user_link,
)
from core.rules import gather_matches
from core.targets import in_group
from core.timeutils import as_utc, utcnow
from core.transfer import give_cards
from core.users import (
    banned,
    bump_group_gather,
    consume_daily,
    ensure_user,
    lazy_reset,
    push_speed,
)
from core import memory

router = Router(name="gather")
log = logging.getLogger("bot.gather")


async def _group_log_link(bot, chat) -> str:
    """Use an existing Group Management link; never mint a fresh invite per gather."""
    if getattr(chat, "username", None):
        from html import escape
        return f'<a href="https://t.me/{escape(str(chat.username), quote=True)}">{esc(chat.title or chat.id)}</a>'
    saved = await db.chats.find_one({"chat_id": int(chat.id)}, {"invite_link": 1})
    link = (saved or {}).get("invite_link")
    if not link:
        try:
            live = await bot.get_chat(int(chat.id))
            link = getattr(live, "invite_link", None)
            if link:
                await db.chats.update_one(
                    {"chat_id": int(chat.id)},
                    {"$set": {"invite_link": link}},
                    upsert=True,
                )
        except Exception:
            log.debug("No existing group invite link for %s", chat.id, exc_info=True)
    if link:
        from html import escape
        return f'<a href="{escape(str(link), quote=True)}">{esc(chat.title or chat.id)}</a>'
    return esc(chat.title or chat.id)


async def _all_gather_log(message: Message, character: dict, rarity: dict | None, speed: float) -> None:
    if not int(getattr(config, "ALL_GATHER_LOG_CHANNEL_ID", 0) or 0):
        return
    from core.formatting import display_name
    from html import escape

    user = await db.users.find_one(
        {"user_id": int(message.from_user.id)},
        {"first_name": 1, "last_name": 1, "display_name": 1},
    ) or {}
    player_name = display_name(user, message.from_user.first_name or str(message.from_user.id))
    player = user_link(int(message.from_user.id), player_name)
    rarity_name = str((rarity or {}).get("name") or "Unknown")
    rarity_tag = re.sub(r"[^A-Za-z0-9_]+", "_", rarity_name).strip("_") or "Unknown"
    group_link = await _group_log_link(message.bot, message.chat)
    text = (
        "⚡️ <b>Gather Log</b>\n"
        f"#{escape(rarity_tag)} , #{int(character['character_id'])} , #{int(message.from_user.id)}\n"
        f"{player} · <code>{int(message.from_user.id)}</code>\n"
        f"{int(character['character_id'])} | {esc(character.get('name') or 'Unknown')}\n"
        f"{badge(rarity)} {esc(rarity_name)}\n"
        f"{speed:.1f}s · chat <code>{int(message.chat.id)}</code> {group_link}"
    )
    await channel_log(message.bot, config.ALL_GATHER_LOG_CHANNEL_ID, text)


@router.message(Command("gather"))
async def gather(message: Message, command: CommandObject) -> None:
    harem_generation = memory.harem_reset_generation
    if memory.harem_reset_active:
        await message.reply("A global harem reset is in progress. Please try gathering again shortly.")
        return
    if not in_group(message):
        await message.reply(
            "🎴 <b>Gathers happen in groups.</b>\n"
            "Add the bot to a group and wait for a character to fall."
        )
        return
    from services.group_guard import enforce_minimum_members

    if await enforce_minimum_members(message.bot, message.chat.id):
        await message.reply("Gathering is unavailable in this group because it does not meet the configured member requirement.")
        return
    if memory.throttle(message.from_user.id, 0.35):
        return
    active, remaining = banned(message.from_user.id)
    if active:
        from core.users import ban_notice
        await message.reply(await ban_notice(message.from_user.id))
        return
    query = (command.args or "").strip()
    if not query:
        await message.reply("Use /gather Name. One full part of the name is enough.")
        return

    drop = await db.current_drops.find_one({"chat_id": message.chat.id})
    if not drop:
        await message.reply("🌫 No character is waiting in this chat.")
        return
    if drop.get("gathered_by"):
        await message.reply(gather_lost(drop["gathered_by"], drop.get("gathered_name") or "someone"))
        return
    expires = as_utc(drop.get("expires_at"))
    now = utcnow()
    if not expires or expires <= now:
        await message.reply(gather_expired())
        return
    if not gather_matches(drop.get("name") or "", query):
        await message.reply(gather_wrong())
        return

    user = await ensure_user(message.from_user)
    user = await lazy_reset(user)
    if int(user.get("daily_gathers") or 0) >= config.GATHER_DAILY_LIMIT:
        await message.reply(gather_limit(config.GATHER_DAILY_LIMIT))
        return

    claimed = await db.current_drops.find_one_and_update(
        {
            "chat_id": message.chat.id,
            "character_id": drop["character_id"],
            "gathered_by": None,
            "expires_at": {"$gt": now},
        },
        {
            "$set": {
                "gathered_by": message.from_user.id,
                "gathered_name": " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
                "gathered_at": now,
            }
        },
    )
    if not claimed:
        fresh = await db.current_drops.find_one({"chat_id": message.chat.id})
        if fresh and fresh.get("gathered_by"):
            await message.reply(gather_lost(fresh["gathered_by"], fresh.get("gathered_name") or "someone"))
        else:
            await message.reply(gather_expired())
        return

    if not await consume_daily(message.from_user.id):
        await _release(message.chat.id, message.from_user.id, drop["character_id"])
        await message.reply(gather_limit(config.GATHER_DAILY_LIMIT))
        return

    character = await db.characters.find_one({"character_id": drop["character_id"]})
    if not character:
        await _release(message.chat.id, message.from_user.id, drop["character_id"])
        await db.users.update_one(
            {"user_id": message.from_user.id},
            {"$inc": {"daily_gathers": -1, "today_gathers": -1, "catch_count": -1}},
        )
        await message.reply("That character was erased before the claim landed.")
        return

    try:
        await give_cards(
            message.from_user.id,
            [int(character["character_id"])],
            expected_generation=harem_generation,
        )
    except Exception:
        log.exception("gather save failed")
        await _release(message.chat.id, message.from_user.id, drop["character_id"])
        await db.users.update_one(
            {"user_id": message.from_user.id, "daily_gathers": {"$gt": 0}},
            {"$inc": {"daily_gathers": -1, "today_gathers": -1, "catch_count": -1}},
        )
        await message.reply("The claim couldn't be saved. The drop is open again — try once more.")
        return
    dropped_at = as_utc(drop.get("dropped_at")) or now
    speed = max(0.0, (now - dropped_at).total_seconds())
    await push_speed(
        message.from_user.id,
        {
            "character_id": int(character["character_id"]),
            "speed": speed,
            "at": now,
            "chat_id": message.chat.id,
            "chat_title": message.chat.title or str(message.chat.id),
            "chat_username": message.chat.username,
        },
    )
    await bump_group_gather(
        message.chat.id,
        message.from_user.id,
        message.chat.title,
        message.chat.username,
    )
    fresh = await db.users.find_one({"user_id": message.from_user.id}, {"daily_gathers": 1})
    left = max(0, config.GATHER_DAILY_LIMIT - int((fresh or {}).get("daily_gathers") or 0))
    from core.catalog import catalog

    rarity = catalog.rarities.get(character.get("rarity_id"))
    collection = catalog.collections.get(character.get("collection_id"))
    # Send the standalone animated emoji first, then replace this exact
    # reply after Telegram has had time to play its native animation.
    sparkle_message = await message.reply("💫")
    await asyncio.sleep(3)
    try:
        await sparkle_message.edit_text(
            gather_success(
                message.from_user.id,
                " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
                character["name"],
                collection["name"] if collection else "Unknown",
                rarity_line(rarity),
                left,
                config.GATHER_DAILY_LIMIT,
                speed,
                character_id=int(character["character_id"]),
            )
        )
    except Exception:
        log.exception("could not edit gather animation message for user %s", message.from_user.id)
    await _all_gather_log(message, character, rarity, speed)
    if speed < config.SUSPICIOUS_GATHER_SPEED:
        await channel_log(
            message.bot,
            config.GATHER_SPEED_CHANNEL_ID,
            (
                "⚡️ <b>Fast gather</b>\n"
                f"{message.from_user.first_name} {message.from_user.last_name or ''} · <code>{message.from_user.id}</code>\n"
                f"#{character['character_id']} {character['name']}\n"
                f"{speed:.1f}s · chat <code>{message.chat.id}</code> {message.chat.title or ''}"
            ),
        )


async def _release(chat_id: int, user_id: int, character_id: int) -> None:
    await db.current_drops.update_one(
        {"chat_id": chat_id, "gathered_by": user_id, "character_id": character_id},
        {"$set": {"gathered_by": None, "gathered_name": None, "gathered_at": None}},
    )
