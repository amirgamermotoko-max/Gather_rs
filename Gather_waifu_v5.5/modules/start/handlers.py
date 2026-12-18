from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

import config
from core.formatting import help_text, welcome_text
from core.users import ensure_user

router = Router(name="start")


def _links() -> InlineKeyboardMarkup | None:
    rows = []
    if config.MAIN_GROUP_LINK:
        rows.append([InlineKeyboardButton(text="✦ Main group", url=config.MAIN_GROUP_LINK)])
    if config.UPDATES_CHANNEL_LINK:
        rows.append([InlineKeyboardButton(text="✦ Update channel", url=config.UPDATES_CHANNEL_LINK)])
    if not rows:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(CommandStart())
async def start(message: Message) -> None:
    private = message.chat.type == "private"
    await ensure_user(message.from_user, started=True if private else None)
    await message.reply(welcome_text(), reply_markup=_links())


@router.message(Command("help"))
async def help_cmd(message: Message) -> None:
    await ensure_user(message.from_user)
    await message.reply(help_text(), reply_markup=_links())


@router.message(Command("cancel"))
async def cancel_idle(message: Message) -> None:
    await message.reply("Nothing is waiting on you.")
