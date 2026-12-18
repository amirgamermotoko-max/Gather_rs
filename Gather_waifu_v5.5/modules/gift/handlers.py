from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from core.audit import channel_log
from core.formatting import gift_caption, user_link
from core.media import send_character
from core.panels import action, bind, btn, drop, markup
from core.rules import parse_id_list
from core.targets import in_group, replied_user
from core.timeutils import fmt_stamp, utcnow
from core.transfer import hold_users, move_one
from core.users import banned, ensure_user, ensure_user_id, open_pending
from services.cards import find_one
from services.pending import bind_message, claim_token, close_token, open_offer

router = Router(name="gift")


async def _edit(callback, session, text: str) -> None:
    try:
        if session.get("media"):
            await callback.message.edit_caption(caption=text, reply_markup=None)
        else:
            await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass


@router.message(Command("gift"))
async def gift_cmd(message: Message, command: CommandObject) -> None:
    if not in_group(message):
        await message.reply("🎁 Gifts are sent inside groups, as a reply to the other collector.")
        return
    active, remaining = banned(message.from_user.id)
    if active:
        from core.users import ban_notice
        await message.reply(await ban_notice(message.from_user.id))
        return
    target = replied_user(message)
    if not target:
        await message.reply("Reply to the collector and send /gift 12.")
        return
    if target.id == message.from_user.id:
        await message.reply("You can't gift a card to yourself.")
        return
    if target.id == message.bot.id:
        await message.reply("The bot doesn't keep a harem.")
        return
    if banned(target.id)[0]:
        await message.reply("That collector is banned, so their harem can't change.")
        return
    ids = parse_id_list(command.args or "", 1)
    if not ids or len(ids) != 1:
        await message.reply("Reply with /gift character-id. One card at a time.")
        return
    user = await ensure_user(message.from_user)
    if ids[0] not in (user.get("harem") or []):
        await message.reply("That card isn't in your harem.")
        return
    character = await find_one(ids[0])
    if not character:
        await message.reply("That character id doesn't exist.")
        return
    await ensure_user_id(target.id, target.first_name or "Player", target.username, target.last_name)
    caption = gift_caption(
        message.from_user.id,
        " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
        target.id,
        " ".join(part for part in (target.first_name or "Player", target.last_name or "") if part),
        character,
        character["collection_name"],
        character.get("rarity"),
        character.get("event"),
    )
    ui = {
        "text": caption,
        "character_id": character["character_id"],
        "from_id": message.from_user.id,
        "to_id": target.id,
        "from_name": " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
        "to_name": " ".join(part for part in (target.first_name or "Player", target.last_name or "") if part),
        "name": character["name"],
        "rarity": (character.get("rarity") or {}).get("name") or "",
    }
    async with hold_users(message.from_user.id, target.id):
        if await open_pending("gift", message.from_user.id) or await open_pending("gift", target.id):
            await message.reply("One of you already has a gift open. Close it before starting another.")
            return
        session = await open_offer(kind="gift", from_id=message.from_user.id, to_id=target.id, ui=ui, has_media=True)
    keyboard = markup([[btn(session["token"], "✅ Confirm", "ok"), btn(session["token"], "✖ Cancel", "no")]])
    sent = await send_character(
        message.bot,
        message.chat.id,
        character,
        caption,
        reply_markup=keyboard,
        reply_to=message.message_id,
    )
    bind(session, sent, media=True)
    await bind_message(session["token"], sent.chat.id, sent.message_id)


@action("gift", "no")
async def cancel_gift(callback, session, arg, state) -> None:
    if callback.from_user.id != session["actor_id"]:
        await callback.answer("Only the giver can confirm or cancel.", show_alert=True)
        return
    claimed = await claim_token(session["token"])
    if not claimed:
        await callback.answer("This gift is no longer open.", show_alert=True)
        return
    await close_token(session["token"], "cancelled")
    drop(session["token"])
    await _edit(callback, session, "✖ <b>Gift cancelled.</b>")
    await callback.answer("Cancelled")


@action("gift", "ok")
async def confirm_gift(callback, session, arg, state) -> None:
    if callback.from_user.id != session["actor_id"]:
        await callback.answer("Only the giver can confirm.", show_alert=True)
        return
    if banned(session["actor_id"])[0]:
        from core.users import ban_notice
        await callback.message.reply(await ban_notice(int(session["actor_id"])))
        await callback.answer("A ban is blocking this gift.", show_alert=True)
        return
    if banned(int(session["data"]["to_id"]))[0]:
        await callback.answer("The recipient is currently banned.", show_alert=True)
        return
    claimed = await claim_token(session["token"])
    if not claimed:
        await callback.answer("This gift is no longer open.", show_alert=True)
        return
    data = session["data"]
    moved = await move_one(int(data["from_id"]), int(data["to_id"]), int(data["character_id"]))
    if not moved:
        await close_token(session["token"], "cancelled")
        drop(session["token"])
        await _edit(callback, session, "❌ <b>Gift failed.</b>\nThat copy isn't in your harem anymore.")
        await callback.answer()
        return
    await close_token(session["token"], "accepted")
    drop(session["token"])
    text = (
        "🎁 <b>Gift sent.</b>\n\n"
        f"{user_link(data['from_id'], data['from_name'])} → {user_link(data['to_id'], data['to_name'])}\n"
        f"<code>{data['character_id']}</code>  {data['name']}"
    )
    await _edit(callback, session, text)
    await callback.answer("Gifted")
    await channel_log(
        callback.bot,
        config.GIFTS_LOG_CHANNEL_ID,
        text + f"\n🕒 {fmt_stamp(utcnow())}\nChat <code>{callback.message.chat.id}</code>",
    )
