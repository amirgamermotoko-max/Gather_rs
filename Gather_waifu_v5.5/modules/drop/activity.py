"""شمارش پیام گروه، آنتی‌اسپم، و دراپ. هیچ‌کدام از این شمارش‌ها لاگ نمی‌شوند."""

from __future__ import annotations

import logging
import re
from datetime import timedelta
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.enums import ChatType
from aiogram.types import Message

import config
from core import memory
from core.db import db
from core.perms import is_privileged
from core.rules import antispam_triggered, countable_text, next_streak
from core.timeutils import utcnow
from core.users import apply_ban, banned, ensure_user, sync_user_identity
from services.drop_engine import perform_drop

log = logging.getLogger("bot.activity")


def _rate_fingerprint(message: Message) -> str | None:
    """Stable fingerprint for text, stickers, captions, and repeated media."""
    text = message.text or message.caption or ""
    if message.text and message.text.lstrip().startswith("/") and not message.caption:
        return None
    normalized = re.sub(r"\s+", " ", text.strip().casefold())[:220]
    if message.sticker:
        return f"sticker:{message.sticker.file_unique_id}"
    for field in ("photo", "video", "animation", "document", "voice", "audio", "video_note"):
        media = getattr(message, field, None)
        if not media:
            continue
        if field == "photo":
            media = media[-1]
        unique_id = getattr(media, "file_unique_id", None)
        if unique_id:
            return f"{field}:{unique_id}:{normalized}"[:300]
    if normalized:
        return f"text:{normalized}"
    return None


class GroupActivityMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        try:
            await self._count(event, data.get("bot"))
        except Exception:
            log.exception("group counter failed")
        return await handler(event, data)

    async def _count(self, message: Message, bot: Bot | None) -> None:
        if message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            return
        from services.group_guard import enforce_minimum_members

        if await enforce_minimum_members(bot, message.chat.id):
            return
        user = message.from_user
        if not user or user.is_bot or bot is None:
            return
        if (message.chat.id, user.id) in memory.wizards:
            return
        if banned(user.id)[0]:
            return

        is_countable = countable_text(message.text, bool(message.sticker))
        fingerprint = _rate_fingerprint(message)
        if not is_countable and not fingerprint:
            return

        chat_id = message.chat.id
        async with memory.chat_lock(chat_id):
            privileged = is_privileged(user.id)
            triggered = False
            if is_countable:
                streak_user, streak_count = next_streak(memory.streaks.get(chat_id, (None, 0)), user.id)
                memory.streaks[chat_id] = (streak_user, streak_count)
                triggered = antispam_triggered(streak_count, privileged, config.ANTISPAM_STREAK)
            rate_reason = None
            if not privileged and not triggered and fingerprint:
                rate_reason = memory.antispam_rate_hit(
                    chat_id,
                    user.id,
                    fingerprint,
                    burst_count=config.ANTISPAM_BURST_MESSAGES,
                    burst_window=config.ANTISPAM_BURST_WINDOW_SECONDS,
                    duplicate_count=config.ANTISPAM_DUPLICATE_MESSAGES,
                    duplicate_window=config.ANTISPAM_DUPLICATE_WINDOW_SECONDS,
                )
            pending_ban = None
            if triggered or rate_reason:
                # First layer (six consecutive countable messages) is preserved.
                # The independent rate layer also sees repeated captions/media,
                # but those messages never change the drop counter.
                memory.streaks[chat_id] = (None, 0)
                until = utcnow() + timedelta(minutes=config.ANTISPAM_BAN_MINUTES)
                pending_ban = {
                    "permanent": False,
                    "until": until,
                    "reason": rate_reason or "Anti-spam: consecutive countable messages",
                    "by": 0,
                    "at": utcnow(),
                    "source": "antispam",
                }
                memory.remember_ban(user.id, pending_ban)
            elif is_countable:
                await _touch_chat(message)
                rative = memory.ratives.get(chat_id) or config.DEFAULT_RATIVE
                memory.counters[chat_id] = memory.counters.get(chat_id, 0) + 1
                should_drop = memory.counters[chat_id] >= rative
                if should_drop:
                    memory.counters[chat_id] = 0
                    try:
                        await perform_drop(bot, message.chat)
                    except Exception:
                        log.exception("drop failed in %s", chat_id)
                        memory.counters[chat_id] = max(0, rative - 8)

        if pending_ban:
            await ensure_user(user)
            await apply_ban(
                user.id,
                permanent=False,
                until=pending_ban["until"],
                reason=pending_ban["reason"],
                by=0,
                source="antispam",
                force=True,
            )
            try:
                await message.reply(
                    f"⛔ <b>Spam guard.</b> Gathering is paused for {config.ANTISPAM_BAN_MINUTES} minutes."
                )
            except Exception:
                pass


async def _touch_chat(message: Message) -> None:
    chat = message.chat
    title = chat.title or ""
    if memory.chat_titles.get(chat.id) == title and chat.id in memory.ratives:
        return
    memory.chat_titles[chat.id] = title
    memory.ratives.setdefault(chat.id, config.DEFAULT_RATIVE)
    await db.chats.update_one(
        {"chat_id": chat.id},
        {
            "$set": {
                "title": title,
                "username": chat.username,
                "type": chat.type,
                "active": True,
                "updated_at": utcnow(),
            },
            "$setOnInsert": {"rative": config.DEFAULT_RATIVE, "added_at": utcnow()},
        },
        upsert=True,
    )


class IdentitySyncMiddleware(BaseMiddleware):
    """Refresh Telegram names on messages, callbacks, and inline queries."""

    async def __call__(self, handler, event, data: dict[str, Any]) -> Any:
        user = getattr(event, "from_user", None)
        if user and not user.is_bot:
            try:
                await sync_user_identity(user)
            except Exception:
                log.exception("user identity sync failed")
        return await handler(event, data)


def setup(dp) -> None:
    identity = IdentitySyncMiddleware()
    # Outer middleware also sees otherwise-unhandled messages and keeps a
    # player's stored profile current across commands and ordinary activity.
    dp.message.outer_middleware(identity)
    dp.callback_query.outer_middleware(identity)
    dp.inline_query.outer_middleware(identity)
    # Count every incoming group message before handler filters run. Using the
    # inner middleware (.middleware) skips plain text messages with no handler.
    dp.message.outer_middleware(GroupActivityMiddleware())
