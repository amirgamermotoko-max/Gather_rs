"""Favourite showcase with an explicit preview/confirm step."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from core.db import db
from core.formatting import character_sheet, clip, esc
from core.media import send_character
from core.panels import action, bind, btn, create, drop, markup
from core.rules import parse_id_list
from core.users import ensure_user, fetch_characters
from services.cards import decorate

router = Router(name="favourite")


def _confirm_keyboard(token: str):
    return markup(
        [[btn(token, "✅ Confirm", "yes"), btn(token, "✖ Cancel", "no")]]
    )


def _card_block(character: dict) -> str:
    view = decorate(character)
    return character_sheet(
        view,
        view.get("collection_name") or "Unknown",
        view.get("rarity"),
        view.get("event"),
    )


@router.message(Command("fav"))
async def fav(message: Message, command: CommandObject) -> None:
    user = await ensure_user(message.from_user)
    args = (command.args or "").strip()
    if not args:
        await _show(message, user)
        return

    if args.lower() in {"clear", "off", "reset", "none"}:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"favs": []}})
        await message.reply(
            "╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇs 」\n"
            "╰─ Your showcase has been cleared. Harem will pick a random card."
        )
        return

    ids = parse_id_list(args, config.MAX_FAVS)
    if not ids:
        await message.reply(
            f"╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇs 」\n"
            f"├─ Use /fav 12 or up to {config.MAX_FAVS} IDs separated by spaces.\n"
            "╰─ /fav clear removes the showcase."
        )
        return
    if len(set(ids)) != len(ids):
        await message.reply("✕ Each favourite ID should appear only once.")
        return

    owned = set(int(cid) for cid in (user.get("harem") or []))
    missing = [cid for cid in ids if cid not in owned]
    if missing:
        await message.reply(
            "╭─「 ⚠️ ᴄᴀʀᴅ ɴᴏᴛ ᴏᴡɴᴇᴅ 」\n"
            "╰─ You don't own: " + ", ".join(f"<code>{cid}</code>" for cid in missing)
        )
        return

    characters = await fetch_characters(ids)
    absent = [cid for cid in ids if cid not in characters]
    if absent:
        await message.reply(
            "╭─「 ⚠️ ᴄᴀʀᴅ ᴜɴᴀᴠᴀɪʟᴀʙʟᴇ 」\n"
            "╰─ These card records no longer exist: " + ", ".join(f"<code>{cid}</code>" for cid in absent)
        )
        return

    session = create(
        actor_id=message.from_user.id,
        kind="favconfirm",
        data={"ids": ids},
        media=(len(ids) == 1),
        ttl=600,
    )
    keyboard = _confirm_keyboard(session["token"])
    try:
        if len(ids) == 1:
            character = characters[ids[0]]
            details_text = (
                "╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇ ᴘʀᴇᴠɪᴇᴡ 」\n"
                "├─ This card will be pinned to your showcase.\n\n"
                f"{_card_block(character)}"
            )
            session["data"]["details_text"] = details_text
            caption = details_text + "\n\n╰─ Confirm to save, or cancel to leave it unchanged."
            sent = await send_character(
                message.bot,
                message.chat.id,
                character,
                clip(caption, 1000),
                reply_markup=keyboard,
                reply_to=message.message_id,
            )
            bind(session, sent, media=True)
        else:
            lines = [
                "╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇ ᴘʀᴇᴠɪᴇᴡ 」",
                f"├─ <b>{len(ids)}</b> cards will be pinned in this order.",
                "",
            ]
            for index, cid in enumerate(ids, start=1):
                lines.append(f"<b>{index}.</b> {_card_block(characters[cid])}")
                if index < len(ids):
                    lines.append("╰──────────────")
            details_text = "\n".join(lines)
            session["data"]["details_text"] = details_text
            preview_text = details_text + "\n\n╰─ Confirm to save, or cancel to leave it unchanged."
            sent = await message.reply(clip(preview_text, 3900), reply_markup=keyboard)
            bind(session, sent, media=False)
    except Exception:
        drop(session["token"])
        raise


async def _show(message: Message, user: dict) -> None:
    favs = list(user.get("favs") or [])
    owned = set(user.get("harem") or [])
    favs = [cid for cid in favs if cid in owned]
    if not favs:
        await message.reply(
            "╭─「 ♡ ʏᴏᴜʀ sʜᴏᴡᴄᴀsᴇ 」\n"
            f"├─ No favourite is pinned yet.\n"
            f"╰─ Pin up to {config.MAX_FAVS} cards with /fav 12 48."
        )
        return

    chars = await fetch_characters(favs)
    lines = [
        "╭─「 ♡ ʏᴏᴜʀ sʜᴏᴡᴄᴀsᴇ 」",
        f"├─ <b>{len(favs)} / {config.MAX_FAVS}</b> pinned cards",
        "",
    ]
    for index, cid in enumerate(favs, start=1):
        character = chars.get(cid)
        if not character:
            lines.append(f"{index}. <code>{cid}</code> · <i>Card unavailable</i>")
            continue
        view = decorate(character)
        lines.append(
            f"{index}. {esc(view.get('name') or 'Unknown')}  ·  <code>{cid}</code>\n"
            f"   {esc(view.get('collection_name') or 'Unknown')}  ·  "
            f"{view.get('rarity', {}).get('emoji', '✨')} {esc(view.get('rarity', {}).get('name') or 'Unknown')}"
        )
    lines.append("\n╰─ Harem and profile use one of these cards for the showcase.")
    await message.reply(clip("\n".join(lines), 3900))


@action("favconfirm", "yes")
async def confirm_favs(callback, session, arg, state) -> None:
    ids = [int(cid) for cid in session["data"].get("ids", [])]
    result = await db.users.update_one(
        {"user_id": int(session["actor_id"]), "harem": {"$all": ids}},
        {"$set": {"favs": ids}},
    )
    if result.matched_count != 1:
        drop(session["token"])
        stale_text = "╭─「 ⚠️ ғᴀᴠᴏᴜʀɪᴛᴇ ᴘʀᴇᴠɪᴇᴡ 」\n╰─ Ownership changed. Run /fav again."
        try:
            if session.get("media"):
                await callback.message.edit_caption(caption=stale_text, reply_markup=None)
            else:
                await callback.message.edit_text(stale_text, reply_markup=None)
        except Exception:
            pass
        await callback.answer("Your harem changed. Please run /fav again.", show_alert=True)
        return

    drop(session["token"])
    details_text = session["data"].get("details_text") or "╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇs 」"
    text = clip(
        details_text + "\n\n╰─ ✅ Saved to your showcase. Harem and profile are updated.",
        1000 if session.get("media") else 3900,
    )
    try:
        if session.get("media"):
            await callback.message.edit_caption(caption=text, reply_markup=None)
        else:
            await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer("Favourite saved")


@action("favconfirm", "no")
async def cancel_favs(callback, session, arg, state) -> None:
    drop(session["token"])
    details_text = session["data"].get("details_text") or "╭─「 ♡ ғᴀᴠᴏᴜʀɪᴛᴇs 」"
    text = clip(
        details_text + "\n\n╰─ ✖ Cancelled. Your showcase was not changed.",
        1000 if session.get("media") else 3900,
    )
    try:
        if session.get("media"):
            await callback.message.edit_caption(caption=text, reply_markup=None)
        else:
            await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer("Cancelled")
