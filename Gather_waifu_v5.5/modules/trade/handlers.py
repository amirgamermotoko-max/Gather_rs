from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from core.audit import channel_log
from core.formatting import trade_text, user_link
from core.panels import action, bind, btn, drop, markup
from core.rules import parse_id_list
from core.targets import in_group, replied_user
from core.timeutils import fmt_stamp, utcnow
from core.transfer import exchange, hold_users
from core.users import banned, ensure_user, ensure_user_id, open_pending
from services.cards import find_one
from services.pending import bind_message, claim_token, close_token, open_offer

router = Router(name="trade")


async def _edit(callback, text: str) -> None:
    try:
        await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass


@router.message(Command("trade"))
async def trade_cmd(message: Message, command: CommandObject) -> None:
    if not in_group(message):
        await message.reply("🤝 Trades happen in groups. Reply to the other collector.")
        return
    if banned(message.from_user.id)[0]:
        from core.users import ban_notice
        await message.reply(await ban_notice(message.from_user.id))
        return
    target = replied_user(message)
    if not target:
        await message.reply("Reply to someone and send /trade your-id their-id.")
        return
    if target.id == message.from_user.id or target.id == message.bot.id:
        await message.reply("You can't trade with yourself, or with the bot.")
        return
    if banned(target.id)[0]:
        await message.reply("That collector is banned and can't accept a trade.")
        return
    ids = parse_id_list(command.args or "", 2)
    if not ids or len(ids) != 2:
        await message.reply("Use /trade offer want while replying. Example: /trade 19 26.")
        return
    offer_id, want_id = ids
    if offer_id == want_id:
        await message.reply("The two cards have to be different.")
        return
    giver = await ensure_user(message.from_user)
    receiver = await ensure_user_id(target.id, target.first_name or "Player", target.username, target.last_name)
    if offer_id not in (giver.get("harem") or []):
        await message.reply("You don't own the card you're offering.")
        return
    if want_id not in (receiver.get("harem") or []):
        await message.reply("They don't own the card you asked for.")
        return
    offer = await find_one(offer_id)
    want = await find_one(want_id)
    if not offer or not want:
        await message.reply("One of those character ids doesn't exist.")
        return
    text = trade_text(
        message.from_user.id,
        " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
        target.id,
        " ".join(part for part in (target.first_name or "Player", target.last_name or "") if part),
        offer,
        want,
    )
    ui = {
        "text": text,
        "from_id": message.from_user.id,
        "to_id": target.id,
        "from_name": " ".join(part for part in (message.from_user.first_name or "Player", message.from_user.last_name or "") if part),
        "to_name": " ".join(part for part in (target.first_name or "Player", target.last_name or "") if part),
        "offer_id": offer_id,
        "want_id": want_id,
        "offer_name": offer["name"],
        "want_name": want["name"],
        "offer_rarity": (offer.get("rarity") or {}).get("name") or "",
        "want_rarity": (want.get("rarity") or {}).get("name") or "",
    }
    async with hold_users(message.from_user.id, target.id):
        if await open_pending("trade", message.from_user.id) or await open_pending("trade", target.id):
            await message.reply("One of you already has a trade open. Close it before starting another.")
            return
        session = await open_offer(
            kind="trade",
            from_id=message.from_user.id,
            to_id=target.id,
            ui=ui,
            has_media=False,
            extra_users=[target.id],
        )
    keyboard = markup(
        [[btn(session["token"], "✅ Accept", "ok"), btn(session["token"], "✖ Decline", "no")]]
    )
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)
    await bind_message(session["token"], sent.chat.id, sent.message_id)


@action("trade", "no")
async def decline(callback, session, arg, state) -> None:
    claimed = await claim_token(session["token"])
    if not claimed:
        await callback.answer("This trade is no longer open.", show_alert=True)
        return
    await close_token(session["token"], "cancelled")
    drop(session["token"])
    who = user_link(callback.from_user.id, " ".join(part for part in (callback.from_user.first_name or "Player", callback.from_user.last_name or "") if part))
    await _edit(callback, f"✖ <b>Trade cancelled</b> by {who}.")
    await callback.answer("Cancelled")


@action("trade", "ok")
async def accept(callback, session, arg, state) -> None:
    data = session["data"]
    if callback.from_user.id != int(data["to_id"]):
        await callback.answer("Only the other collector can accept.", show_alert=True)
        return
    if banned(callback.from_user.id)[0]:
        from core.users import ban_notice
        await callback.message.reply(await ban_notice(callback.from_user.id))
        await callback.answer("A ban is blocking this trade.", show_alert=True)
        return
    if banned(int(data["from_id"]))[0]:
        await callback.answer("The other collector is currently banned.", show_alert=True)
        return
    claimed = await claim_token(session["token"])
    if not claimed:
        await callback.answer("This trade is no longer open.", show_alert=True)
        return
    result = await exchange(int(data["from_id"]), int(data["offer_id"]), int(data["to_id"]), int(data["want_id"]))
    if result != "ok":
        await close_token(session["token"], "cancelled")
        drop(session["token"])
        await _edit(callback, "❌ <b>Trade failed.</b>\nOne of the cards left its harem before the accept.")
        await callback.answer()
        return
    await close_token(session["token"], "accepted")
    drop(session["token"])
    text = (
        "✅ <b>Trade accepted.</b>\n\n"
        f"{user_link(data['from_id'], data['from_name'])} gave "
        f"<code>{data['offer_id']}</code> {data['offer_name']}\n"
        f"{user_link(data['to_id'], data['to_name'])} gave "
        f"<code>{data['want_id']}</code> {data['want_name']}"
    )
    await _edit(callback, text)
    await callback.answer("Traded")
    await channel_log(
        callback.bot,
        config.TRADES_LOG_CHANNEL_ID,
        text
        + f"\n{data.get('offer_rarity')} ↔ {data.get('want_rarity')}\n"
        + f"🕒 {fmt_stamp(utcnow())}\nChat <code>{callback.message.chat.id}</code>",
    )
