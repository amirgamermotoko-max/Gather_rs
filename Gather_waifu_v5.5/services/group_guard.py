"""Persistent group policies: minimum membership and invite-link permissions."""

from __future__ import annotations

import logging
import time
from typing import Any

from aiogram.enums import ChatMemberStatus

from core.db import db

log = logging.getLogger("bot.group_guard")
_SETTINGS_ID = "group_management"
_settings: dict[str, Any] = {
    "min_group_members": 0,
    "force_invite_link": False,
}
_min_checks: dict[int, tuple[float, int | None]] = {}
_leave_attempts: dict[int, float] = {}
_invite_checks: dict[int, tuple[float, bool]] = {}
_warning_at: dict[int, float] = {}
_bot_user_id: int | None = None

INVITE_WARNING = (
    "⚠️ <b>Group permissions required</b>\n"
    "Please promote me to an administrator and enable <b>Invite Users / Add Users</b>. "
    "Drops are paused until this permission is restored.\n\n"
    "⚠️ <b>دسترسی گروه لازم است</b>\n"
    "لطفاً ربات را ادمین کنید و دسترسی <b>دعوت کاربران / افزودن کاربران</b> را فعال کنید. "
    "تا زمان فعال‌شدن این دسترسی، دراپ‌ها متوقف می‌مانند."
)


async def warmup() -> None:
    doc = await db.bot_settings.find_one({"_id": _SETTINGS_ID})
    if doc:
        _settings["min_group_members"] = max(0, int(doc.get("min_group_members") or 0))
        _settings["force_invite_link"] = bool(doc.get("force_invite_link"))
    else:
        _settings["min_group_members"] = 0
        _settings["force_invite_link"] = False
    _min_checks.clear()
    _leave_attempts.clear()
    _invite_checks.clear()
    log.info("group policies: minimum=%s force_invite_link=%s", _settings["min_group_members"], _settings["force_invite_link"])


def minimum_members() -> int:
    return max(0, int(_settings.get("min_group_members") or 0))


def invite_link_required() -> bool:
    return bool(_settings.get("force_invite_link"))


async def set_minimum_members(count: int) -> None:
    value = max(0, int(count))
    await db.bot_settings.update_one(
        {"_id": _SETTINGS_ID},
        {"$set": {"min_group_members": value}},
        upsert=True,
    )
    _settings["min_group_members"] = value
    _min_checks.clear()
    _leave_attempts.clear()


async def set_invite_link_required(enabled: bool = True) -> None:
    await db.bot_settings.update_one(
        {"_id": _SETTINGS_ID},
        {"$set": {"force_invite_link": bool(enabled)}},
        upsert=True,
    )
    _settings["force_invite_link"] = bool(enabled)
    _invite_checks.clear()
    _warning_at.clear()


async def _member_count(bot, chat_id: int, *, force: bool = False) -> int | None:
    now = time.monotonic()
    cached = _min_checks.get(int(chat_id))
    if not force and cached and now - cached[0] < 180:
        return cached[1]
    try:
        count = int(await bot.get_chat_member_count(int(chat_id)))
    except Exception:
        log.exception("could not read member count for %s", chat_id)
        _min_checks[int(chat_id)] = (now, None)
        return None
    _min_checks[int(chat_id)] = (now, count)
    if len(_min_checks) > 5000:
        cutoff = now - 900
        for key, (stamp, _count) in list(_min_checks.items()):
            if stamp < cutoff:
                _min_checks.pop(key, None)
    return count


async def enforce_minimum_members(bot, chat_id: int, *, force: bool = False) -> bool:
    """Return True when the bot left (or must not continue in) this group."""
    minimum = minimum_members()
    if minimum <= 0:
        return False
    count = await _member_count(bot, chat_id, force=force)
    if count is None:
        # The threshold cannot be verified; do not allow a drop on an unknown count.
        return True
    if count >= minimum:
        return False
    last_attempt = _leave_attempts.get(int(chat_id), 0.0)
    if time.monotonic() - last_attempt >= 120:
        _leave_attempts[int(chat_id)] = time.monotonic()
        if len(_leave_attempts) > 5000:
            cutoff = time.monotonic() - 900
            for key, stamp in list(_leave_attempts.items()):
                if stamp < cutoff:
                    _leave_attempts.pop(key, None)
        try:
            await bot.leave_chat(int(chat_id))
            await db.chats.update_one(
                {"chat_id": int(chat_id)},
                {"$set": {"active": False, "left_reason": "below_minimum_members"}},
            )
            _leave_attempts.pop(int(chat_id), None)
            log.info("left group %s: %s members < minimum %s", chat_id, count, minimum)
        except Exception:
            log.exception("could not leave small group %s", chat_id)
    # Never continue to spawn drops in a group that violates the threshold,
    # even when Telegram refuses the leave request.
    return True


async def has_invite_rights(bot, chat_id: int, *, force: bool = False) -> bool:
    global _bot_user_id
    now = time.monotonic()
    cached = _invite_checks.get(int(chat_id))
    if not force and cached and now - cached[0] < 60:
        return cached[1]
    try:
        if _bot_user_id is None:
            _bot_user_id = int((await bot.get_me()).id)
        member = await bot.get_chat_member(int(chat_id), _bot_user_id)
        status = member.status
        allowed = status == ChatMemberStatus.CREATOR or (
            status == ChatMemberStatus.ADMINISTRATOR
            and bool(getattr(member, "can_invite_users", False))
        )
    except Exception:
        log.exception("could not verify invite rights for %s", chat_id)
        allowed = False
    _invite_checks[int(chat_id)] = (now, allowed)
    if len(_invite_checks) > 5000:
        cutoff = now - 600
        for key, (stamp, _allowed) in list(_invite_checks.items()):
            if stamp < cutoff:
                _invite_checks.pop(key, None)
    return allowed


async def notify_invite_missing(bot, chat_id: int, *, force: bool = False) -> None:
    now = time.monotonic()
    previous = _warning_at.get(int(chat_id), 0.0)
    if not force and now - previous < 1800:
        return
    if len(_warning_at) > 5000:
        cutoff = now - 3600
        for key, stamp in list(_warning_at.items()):
            if stamp < cutoff:
                _warning_at.pop(key, None)
    try:
        await bot.send_message(int(chat_id), INVITE_WARNING)
        _warning_at[int(chat_id)] = now
    except Exception:
        log.exception("could not send invite-rights warning to %s", chat_id)


async def group_can_drop(bot, chat) -> bool:
    chat_id = int(chat.id)
    if await enforce_minimum_members(bot, chat_id):
        return False
    if not invite_link_required():
        return True
    allowed = await has_invite_rights(bot, chat_id)
    if not allowed:
        await notify_invite_missing(bot, chat_id)
        return False
    return True


async def describe_invite_status(bot, chat_id: int) -> tuple[bool, str]:
    allowed = await has_invite_rights(bot, chat_id, force=True)
    return allowed, "Admin · invite link permission" if allowed else "Missing administrator invite permission"
