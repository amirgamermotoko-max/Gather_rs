"""پیدا کردن کاربر هدف از ریپلای یا آیدی."""

from __future__ import annotations

from aiogram.enums import ChatType

from core.db import db


def in_group(message) -> bool:
    return message.chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}


def replied_user(message):
    reply = message.reply_to_message
    if not reply or not reply.from_user or reply.from_user.is_bot:
        return None
    return reply.from_user


async def describe(bot, user_id: int) -> tuple[str, str | None]:
    doc = await db.users.find_one({"user_id": int(user_id)}, {"first_name": 1, "last_name": 1, "display_name": 1, "username": 1})
    if doc and doc.get("first_name"):
        return doc.get("display_name") or " ".join(part for part in (doc.get("first_name") or "", doc.get("last_name") or "") if part) or str(user_id), doc.get("username")
    try:
        chat = await bot.get_chat(int(user_id))
        return " ".join(part for part in (chat.first_name or "", chat.last_name or "") if part) or str(user_id), chat.username
    except Exception:
        return str(user_id), None


async def target_from(message, bot, args: str | None):
    """ریپلای اولویت دارد. وگرنه اولین عدد آرگومان، کاربر است و بقیه متن برمی‌گردد."""
    replied = replied_user(message)
    if replied:
        return replied.id, " ".join(part for part in (replied.first_name or "", replied.last_name or "") if part) or str(replied.id), replied.username, (args or "").strip()
    parts = (args or "").split()
    if not parts or not parts[0].isdigit():
        return None
    user_id = int(parts[0])
    name, username = await describe(bot, user_id)
    return user_id, name, username, " ".join(parts[1:]).strip()
