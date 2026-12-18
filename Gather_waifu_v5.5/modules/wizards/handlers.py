"""ورودی متن و مدیا برای پنل‌هایی که منتظر پیام بعدی‌اند."""

from __future__ import annotations

from aiogram import Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from core.wizards import MEDIA_SINKS, TEXT_SINKS, Wizard, finish

router = Router(name="wizards")


async def _cancel_upload_panel(bot, data: dict) -> None:
    purpose = data.get("purpose")
    token = data.get("token")
    if not token:
        return
    from core.panels import SESSIONS, drop, edit_bound

    session = SESSIONS.get(token)
    if not session:
        return
    if session.get("kind") == "upload" and purpose in {"upload_name", "upload_new_meta", "upload_artist"}:
        text = "✖ <b>Upload cancelled.</b> Nothing was archived."
    elif session.get("kind") == "requestart" and str(purpose or "").startswith("request_art_"):
        text = "✖ <b>Art request cancelled.</b> Nothing was submitted."
    elif session.get("kind") == "resetall" and purpose == "resetall_phrase":
        text = "✖ <b>Global harem reset cancelled.</b> No data was changed."
    else:
        return
    try:
        await edit_bound(bot, session, text, None)
    except Exception:
        pass
    finally:
        drop(token)


@router.message(Command("cancel"))
async def cancel_anywhere(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if not current:
        raise SkipHandler()
    data = await state.get_data()
    await _cancel_upload_panel(message.bot, data)
    await finish(state, message)
    await message.reply("✖ <b>Cancelled.</b> Nothing was saved from that prompt.")


@router.message(Wizard.text)
async def on_text(message: Message, state: FSMContext) -> None:
    if message.text and message.text.startswith("/") and not message.text.startswith("/cancel"):
        await _cancel_upload_panel(message.bot, await state.get_data())
        await finish(state, message)
        raise SkipHandler()
    if message.text and message.text.startswith("/cancel"):
        await _cancel_upload_panel(message.bot, await state.get_data())
        await finish(state, message)
        await message.reply("✖ <b>Cancelled.</b>")
        return
    if not message.text:
        await message.reply("I need a text reply here. /cancel if you want out.")
        return
    data = await state.get_data()
    sink = TEXT_SINKS.get(data.get("purpose"))
    if sink is None:
        await finish(state, message)
        await message.reply("That prompt already expired. Start the command again.")
        return
    await sink(message, state, data.get("token"))


@router.message(Wizard.media)
async def on_media(message: Message, state: FSMContext) -> None:
    if message.text and message.text.startswith("/") and not message.text.startswith("/cancel"):
        await _cancel_upload_panel(message.bot, await state.get_data())
        await finish(state, message)
        raise SkipHandler()
    if message.text and message.text.startswith("/cancel"):
        await _cancel_upload_panel(message.bot, await state.get_data())
        await finish(state, message)
        await message.reply("✖ <b>Cancelled.</b>")
        return
    data = await state.get_data()
    sink = MEDIA_SINKS.get(data.get("purpose"))
    if sink is None:
        await finish(state, message)
        await message.reply("That prompt already expired. Start the command again.")
        return
    await sink(message, state, data.get("token"))
