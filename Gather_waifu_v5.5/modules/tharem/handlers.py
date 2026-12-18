"""انتقال کامل هارم، فقط برای ادمینی که دسترسی tharem دارد."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.db import db
from core.formatting import user_link
from core.panels import action, bind, btn, create, drop, markup, renderer
from core.perms import gate, has_perm
from core.targets import describe, target_from
from core.transfer import transfer_harem
from core.users import ensure_user_id

router = Router(name="tharem")


@renderer("tharem")
async def render_tharem(session: dict):
    data = session["data"]
    text = (
        "✦ <b>Transfer harem</b> ✦\n\n"
        f"From  {user_link(data['source_id'], data.get('source_name'))}\n"
        f"<code>{data['source_id']}</code>\n"
        f"Cards now  <b>{data['cards']}</b>  ·  unique <b>{data['unique']}</b>\n\n"
        f"To  {user_link(data['dest_id'], data.get('dest_name'))}\n"
        f"<code>{data['dest_id']}</code>\n\n"
        "Favourites on the source are cleared. Whatever is in the harem at confirm time moves."
    )
    keyboard = markup([[btn(session["token"], "✅ Transfer", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    return text, keyboard


@router.message(Command("tharem"))
async def tharem_cmd(message: Message, command: CommandObject) -> None:
    if not await gate(message, "tharem"):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply(
            "Reply to the source and send /tharem destination-id,\n"
            "or send /tharem source-id destination-id."
        )
        return
    source_id, source_name, source_username, rest = found
    dest_raw = rest.split()[0] if rest else ""
    if not dest_raw.isdigit():
        await message.reply("I still need the destination id.")
        return
    dest_id = int(dest_raw)
    if source_id == dest_id:
        await message.reply("Source and destination are the same person.")
        return
    if source_id == message.bot.id or dest_id == message.bot.id:
        await message.reply("The bot doesn't keep a harem.")
        return
    await ensure_user_id(source_id, source_name, source_username)
    dest_name, dest_username = await describe(message.bot, dest_id)
    await ensure_user_id(dest_id, dest_name, dest_username)
    source = await db.users.find_one({"user_id": source_id}, {"harem": 1})
    harem = list((source or {}).get("harem") or [])
    session = create(
        actor_id=message.from_user.id,
        kind="tharem",
        data={
            "source_id": source_id,
            "source_name": source_name,
            "dest_id": dest_id,
            "dest_name": dest_name,
            "cards": len(harem),
            "unique": len(set(harem)),
        },
    )
    text, keyboard = await render_tharem(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("tharem", "no")
async def cancel(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Transfer cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("tharem", "yes")
async def confirm(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "tharem"):
        await callback.answer("Access denied.", show_alert=True)
        return
    data = session["data"]
    moved = await transfer_harem(int(data["source_id"]), int(data["dest_id"]))
    await audit(
        callback.from_user.id,
        "tharem",
        f"{data['source_id']} → {data['dest_id']} · {moved} cards",
        source_id=data["source_id"],
        dest_id=data["dest_id"],
        cards=moved,
    )
    drop(session["token"])
    try:
        await callback.message.edit_text(
            "✅ <b>Harem moved.</b>\n"
            f"{user_link(data['source_id'], data.get('source_name'))} → "
            f"{user_link(data['dest_id'], data.get('dest_name'))}\n"
            f"<b>{moved}</b> cards.",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Transferred")
