from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core import memory
from core.audit import audit
from core.db import db
from core.perms import gate
from core.rules import parse_positive_int
from core.targets import in_group
from core.timeutils import utcnow

router = Router(name="changerative")


@router.message(Command("changerative"))
async def change_rative(message: Message, command: CommandObject) -> None:
    if not await gate(message, "changerative"):
        return
    if not in_group(message):
        await message.reply("This only changes the group you're standing in.")
        return
    value = parse_positive_int(command.args or "", minimum=1, maximum=100_000)
    if value is None:
        current = memory.ratives.get(message.chat.id)
        shown = current if current else "the default"
        await message.reply(f"Use /changerative 80.\nThis group is currently at <b>{shown}</b>.")
        return
    memory.ratives[message.chat.id] = value
    memory.counters[message.chat.id] = 0
    await db.chats.update_one(
        {"chat_id": message.chat.id},
        {
            "$set": {
                "rative": value,
                "title": message.chat.title or str(message.chat.id),
                "type": message.chat.type,
                "active": True,
                "updated_at": utcnow(),
            },
            "$setOnInsert": {"added_at": utcnow()},
        },
        upsert=True,
    )
    await audit(
        message.from_user.id,
        "changerative",
        f"chat {message.chat.id} → every {value} messages",
        chat_id=message.chat.id,
        rative=value,
    )
    await message.reply(
        f"✅ This group now drops a character every <b>{value}</b> countable messages.\n"
        "The counter was reset."
    )
