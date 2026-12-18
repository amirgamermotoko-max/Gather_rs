from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from core.db import db
from core.formatting import esc, panel_title
from core.media import send_character
from core.panels import action, bind, btn, create, markup, renderer
from core.rules import parse_positive_int
from services.cards import check_text, search_by_name

router = Router(name="check")


async def _send_card(message_or_bot, chat_id: int, character_id: int, reply_to: int | None = None):
    bot = message_or_bot if hasattr(message_or_bot, "send_photo") else message_or_bot.bot
    text = await check_text(character_id, with_holders=True, bot=bot)
    character = await db.characters.find_one({"character_id": int(character_id)})
    if not text or not character:
        return False
    await send_character(bot, chat_id, character, text, reply_to=reply_to)
    return True


@router.message(Command("check"))
async def check_cmd(message: Message, command: CommandObject) -> None:
    args = (command.args or "").strip()
    if not args and message.reply_to_message:
        drop = await db.current_drops.find_one(
            {"chat_id": message.chat.id, "message_id": message.reply_to_message.message_id}
        )
        if drop:
            ok = await _send_card(message, message.chat.id, drop["character_id"], message.message_id)
            if not ok:
                await message.reply("That card no longer exists.")
            return
    if not args:
        await message.reply("Use /check 12 or /check Yor.")
        return
    if args.isdigit():
        cid = int(args)
        if not await _send_card(message, message.chat.id, cid, message.message_id):
            await message.reply(f"No character with id <code>{cid}</code>.")
        return
    matches = await search_by_name(args, limit=8)
    if not matches:
        await message.reply(f"Nothing matched <b>{esc(args)}</b>.")
        return
    if len(matches) == 1:
        await _send_card(message, message.chat.id, matches[0]["character_id"], message.message_id)
        return
    session = create(
        actor_id=message.from_user.id,
        kind="checkpick",
        data={"ids": [item["character_id"] for item in matches]},
    )
    lines = [panel_title("CARD SEARCH RESULTS", "🔎"), f"├─ {len(matches)} matches for <b>{esc(args)}</b>", ""]
    rows = []
    for item in matches:
        lines.append(f"├─ <code>{item['character_id']}</code>  {esc(item['name'])}")
        rows.append([btn(session["token"], f"{item['character_id']} {item['name']}"[:34], "pick", item["character_id"])])
    rows.append([btn(session["token"], "✖ Close", "cl")])
    sent = await message.reply("\n".join(lines), reply_markup=markup(rows))
    bind(session, sent, media=False)


@renderer("checkpick")
async def render_pick(session: dict):
    return None, None


@action("checkpick", "pick")
async def pick(callback, session, arg, state) -> None:
    if not arg or not str(arg).isdigit():
        await callback.answer()
        return
    ok = await _send_card(callback.bot, callback.message.chat.id, int(arg), callback.message.message_id)
    if not ok:
        await callback.answer("That card is gone.", show_alert=True)
        return
    await callback.answer()


@router.callback_query(F.data.regexp(r"^inf:\d+$"))
async def expand_inline(callback: CallbackQuery) -> None:
    character_id = int(callback.data.split(":")[1])
    text = await check_text(character_id, with_holders=True, bot=callback.bot)
    if not text:
        await callback.answer("That card is gone.", show_alert=True)
        return
    try:
        if callback.inline_message_id:
            await callback.bot.edit_message_caption(
                inline_message_id=callback.inline_message_id,
                caption=text,
                reply_markup=None,
            )
        elif callback.message and (callback.message.photo or callback.message.video or callback.message.animation):
            await callback.message.edit_caption(caption=text, reply_markup=None)
        elif callback.message:
            await _send_card(callback.bot, callback.message.chat.id, character_id)
        await callback.answer()
    except Exception:
        await callback.answer("Couldn't expand this card.", show_alert=True)


_ = parse_positive_int
