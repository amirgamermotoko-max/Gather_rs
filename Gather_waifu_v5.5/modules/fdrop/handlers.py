from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core import memory
from core.audit import audit
from core.db import db
from core.perms import gate
from core.targets import in_group
from services.drop_engine import perform_drop

router = Router(name="fdrop")


@router.message(Command("fdrop"))
async def fdrop(message: Message, command: CommandObject) -> None:
    if not await gate(message, "fdrop"):
        return
    if not in_group(message):
        await message.reply("Force drop only works inside a group.")
        return
    args = (command.args or "").strip()
    forced = None
    if args:
        if not args.isdigit():
            await message.reply("Use /fdrop for a normal roll, or /fdrop 12.")
            return
        forced = await db.characters.find_one({"character_id": int(args)})
        if not forced:
            await message.reply("No character with that id.")
            return
    async with memory.chat_lock(message.chat.id):
        memory.counters[message.chat.id] = 0
        try:
            dropped = await perform_drop(message.bot, message.chat, forced=forced)
        except Exception as exc:
            await message.reply(f"Drop failed: {exc}")
            return
    if not dropped:
        await message.reply("No eligible card could be rolled.")
        return
    await audit(
        message.from_user.id,
        "fdrop",
        f"{dropped['character_id']} {dropped['name']} in {message.chat.id}"
        + (" (forced id)" if forced else " (rolled)"),
        chat_id=message.chat.id,
        character_id=dropped["character_id"],
        name=dropped["name"],
        forced=bool(forced),
    )
