"""ویرایش کارت. هر ذخیره، پیام تازه‌ای در چنل دیتابیس و بکاپ می‌سازد."""

from __future__ import annotations

import re

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from core.audit import audit
from core.catalog import by_name, catalog, events_sorted, rarities_sorted
from core.db import db
from core.formatting import character_sheet, clip, esc, price_line, roster_line
from core.media import detect_media, detect_thumbnail_file_id, edit_panel_media, send_character
from core.panels import action, bind, btn, create, drop, markup, nav_row, redraw, redraw_token, renderer
from core.perms import gate, has_perm, is_owner
from core.rules import paginate, parse_positive_int
from core.ui import columns
from core.wizards import ask_media, ask_text, finish, media_sink, text_sink
from services.cards import apply_character_update, find_one
from services.maintenance import delete_character, strip_character

router = Router(name="update")


async def _load(session: dict):
    return await find_one(session["data"]["character_id"])


@renderer("update")
async def render_update(session: dict):
    token = session["token"]
    view = session["data"].get("view") or "main"
    owner = is_owner(session["actor_id"])
    character = await _load(session)
    if not character:
        return "This card no longer exists.", markup([[btn(token, "✖ Close", "cl")]])
    if view == "artist":
        page_size = 10
        total = await db.artists.count_documents({})
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(max(0, int(session["data"].get("artist_page") or 0)), pages - 1)
        session["data"]["artist_page"] = page
        artists = await db.artists.find({}).sort("name", 1).skip(page * page_size).limit(page_size).to_list(page_size)
        rows = [[btn(token, "∅ None", "setartist", 0)]]
        pair = []
        for artist in artists:
            artist_id = int(artist["user_id"])
            mark = "• " if artist_id == int(character.get("artist_id") or 0) else ""
            pair.append(btn(token, f"{mark}{artist.get('name') or artist_id}"[:30], "setartist", artist_id))
            if len(pair) == 2:
                rows.append(pair)
                pair = []
        if pair:
            rows.append(pair)
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "artist_prev"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "artist_next"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "back")])
        return (
            f"🎨 <b>Artist for</b> {esc(character['name'])}\n"
            f"Choose a registered artist, or None. <i>Page {page + 1}/{pages}</i>",
            markup(rows),
        )
    if view == "rarity":
        rows = []
        pair = []
        for rarity in rarities_sorted():
            mark = "• " if rarity["rarity_id"] == character.get("rarity_id") else ""
            pair.append(btn(token, f"{mark}{rarity.get('emoji') or ''} {rarity['name']}"[:30], "setr", rarity["rarity_id"]))
            if len(pair) == 2:
                rows.append(pair)
                pair = []
        if pair:
            rows.append(pair)
        rows.append([btn(token, "‹ Back", "back")])
        text = f"✨ <b>Rarity for</b> {esc(character['name'])}\nPick one. Order is the archive order."
        return text, markup(rows)
    if view == "event":
        session["data"]["page_key"] = "page"
        events = events_sorted()
        chunk, page, pages = paginate(events, int(session["data"].get("page") or 0), 12)
        session["data"]["page"] = page
        buttons = [btn(token, "∅ None", "sete", 0)]
        for event in chunk:
            mark = "• " if event["event_id"] == character.get("event_id") else ""
            buttons.append(btn(token, f"{mark}{event.get('emoji') or ''} {event['name']}"[:28], "sete", event["event_id"]))
        rows = columns(buttons, 3)
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "back")])
        return f"🎭 <b>Event for</b> {esc(character['name'])}", markup(rows)
    if view == "reset":
        holders = await db.users.count_documents({"harem": character["character_id"]})
        text = (
            "↺ <b>Reset gathers</b>\n\n"
            f"{esc(character['name'])}  <code>{character['character_id']}</code>\n"
            f"Copies in harems: <b>{int(character.get('total_gathers') or 0)}</b>\n"
            f"Collectors: <b>{holders}</b>\n\n"
            "Owner only. Favourites pointing at it are cleared too."
        )
        rows = [[btn(token, "✅ Reset", "doreset"), btn(token, "‹ Back", "back")]]
        return text, markup(rows)
    if view == "delete":
        holders = await db.users.count_documents({"harem": character["character_id"]})
        text = (
            "🗑 <b>Delete character</b>\n\n"
            f"{roster_line(character['character_id'], character['name'], character.get('rarity'), character.get('event'))}\n"
            f"Copies to strip: <b>{int(character.get('total_gathers') or 0)}</b> from <b>{holders}</b> harems.\n\n"
            "The card leaves the database after the harems are cleaned."
        )
        rows = [[btn(token, "✅ Delete", "dodelete"), btn(token, "‹ Back", "back")]]
        return clip(text, 1000), markup(rows)
    artist_doc = await db.artists.find_one({"user_id": int(character["artist_id"])}) if character.get("artist_id") else None
    artist_label = esc(character.get("artist_name") or (artist_doc or {}).get("name") or "None")
    body = "\n".join(
        [
            "✦ <b>Update card</b> ✦",
            "",
            character_sheet(character, character["collection_name"], character.get("rarity"), character.get("event")),
            f"├─ 🎨 <b>Artist:</b> {artist_label}",
            price_line(character.get("rarity"), int(character.get("total_gathers") or 0)),
            f"📦 <b>Copies</b>  {int(character.get('total_gathers') or 0)}",
        ]
    )
    rows = [
        [btn(token, "🖼 Photo", "photo"), btn(token, "✏️ Name", "name")],
        [btn(token, "✨ Rarity", "rarity"), btn(token, "🎭 Event", "event")],
        [btn(token, "🎌 Collection", "collection"), btn(token, "🎨 Artist", "artist")],
    ]
    if owner:
        rows.append([btn(token, "↺ Reset gathers", "reset"), btn(token, "🗑 Delete", "delete")])
    rows.append([btn(token, "✖ Close", "cl")])
    return clip(body, 1000), markup(rows)


async def _open(message: Message, character_id: int) -> None:
    character = await find_one(character_id)
    if not character:
        await message.reply(f"No character <code>{character_id}</code>.")
        return
    session = create(
        actor_id=message.from_user.id,
        kind="update",
        media=True,
        data={"character_id": character_id, "view": "main", "page": 0, "page_key": "page"},
    )
    text, keyboard = await render_update(session)
    sent = await send_character(
        message.bot,
        message.chat.id,
        character,
        text,
        reply_markup=keyboard,
        reply_to=message.message_id,
    )
    bind(session, sent, media=True)


@router.message(Command("update"))
async def update_cmd(message: Message, command: CommandObject) -> None:
    if not await gate(message, "update"):
        return
    character_id = parse_positive_int(command.args or "", minimum=1, maximum=10**9)
    if not character_id:
        await message.reply("Use /update 12.")
        return
    await _open(message, character_id)


def _guard(callback, session) -> bool:
    return has_perm(callback.from_user.id, "update")


async def _mutate(
    message_or_cb,
    token: str,
    changes: dict,
    *,
    file_id=None,
    file_type=None,
    thumbnail_source_file_id=None,
    note: str,
):
    session = __import__("core.panels", fromlist=["SESSIONS"]).SESSIONS.get(token)
    if not session:
        target = message_or_cb if hasattr(message_or_cb, "reply") else message_or_cb.message
        await target.reply("That update panel expired.")
        return
    raw = await db.characters.find_one({"character_id": session["data"]["character_id"]})
    if not raw:
        await message_or_cb.reply("That card is already gone.")
        return
    bot = message_or_cb.bot
    await apply_character_update(
        bot,
        raw,
        changes,
        file_id=file_id,
        file_type=file_type,
        thumbnail_source_file_id=thumbnail_source_file_id,
    )
    user = message_or_cb.from_user
    await audit(user.id, "update", f"#{raw['character_id']} {note}", character_id=raw["character_id"], note=note)
    session["data"]["view"] = "main"
    try:
        await redraw_token(bot, token)
    except Exception:
        pass
    if file_id:
        text, keyboard = await render_update(session)
        try:
            fresh = await db.characters.find_one({"character_id": raw["character_id"]})
            await edit_panel_media(bot, session, fresh, text, keyboard)
        except Exception:
            pass


@action("update", "photo")
async def ask_photo(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    await ask_media(state, callback.message, session["token"], "update_photo", "🖼 Send the new photo, video, or GIF.")
    await callback.answer()


@action("update", "name")
async def ask_name(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    await ask_text(state, callback.message, session["token"], "update_name", "✏️ Send the new character name.")
    await callback.answer()


@action("update", "collection")
async def ask_collection(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    await ask_text(
        state,
        callback.message,
        session["token"],
        "update_collection",
        "🎌 Send the new collection name. It has to exist already.",
    )
    await callback.answer()


@action("update", "rarity")
async def open_rarity(callback, session, arg, state) -> None:
    session["data"]["view"] = "rarity"
    await redraw(callback, session)


@action("update", "artist")
async def open_artist(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"]["view"] = "artist"
    session["data"]["artist_page"] = 0
    await redraw(callback, session)


@action("update", "artist_prev")
async def artist_prev(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"]["artist_page"] = max(0, int(session["data"].get("artist_page") or 0) - 1)
    await redraw(callback, session)


@action("update", "artist_next")
async def artist_next(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"]["artist_page"] = int(session["data"].get("artist_page") or 0) + 1
    await redraw(callback, session)


@action("update", "setartist")
async def set_artist(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    artist_id = int(arg or 0) or None
    artist_name = None
    if artist_id is not None:
        artist = await db.artists.find_one({"user_id": artist_id})
        if not artist:
            await callback.answer("That artist is not registered.", show_alert=True)
            return
        artist_name = str(artist.get("name") or "").strip()
        if not artist_name:
            await callback.answer("That artist has no display name.", show_alert=True)
            return
    raw = await db.characters.find_one({"character_id": int(session["data"]["character_id"])})
    if not raw:
        await callback.answer("That card is gone.", show_alert=True)
        return
    await apply_character_update(callback.bot, raw, {"artist_id": artist_id, "artist_name": artist_name})
    await audit(callback.from_user.id, "update", f"card {raw['character_id']} artist → {artist_id or 'None'}", character_id=raw["character_id"], artist_id=artist_id)
    session["data"]["view"] = "main"
    await redraw(callback, session, "Artist updated")


@action("update", "event")
async def open_event(callback, session, arg, state) -> None:
    session["data"]["view"] = "event"
    session["data"]["page"] = 0
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("update", "reset")
async def open_reset(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "reset"
    await redraw(callback, session)


@action("update", "delete")
async def open_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "delete"
    await redraw(callback, session)


@action("update", "back")
async def back(callback, session, arg, state) -> None:
    session["data"]["view"] = "main"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("update", "setr")
async def set_rarity(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    rarity = catalog.rarities.get(int(arg))
    if not rarity:
        await callback.answer("That rarity is gone.", show_alert=True)
        return
    raw = await db.characters.find_one({"character_id": session["data"]["character_id"]})
    if not raw:
        await callback.answer("That card is gone.", show_alert=True)
        return
    await apply_character_update(callback.bot, raw, {"rarity_id": rarity["rarity_id"]})
    await audit(
        callback.from_user.id,
        "update",
        f"#{raw['character_id']} rarity → {rarity['name']}",
        character_id=raw["character_id"],
        rarity_id=rarity["rarity_id"],
    )
    session["data"]["view"] = "main"
    await redraw(callback, session, "Rarity updated")


@action("update", "sete")
async def set_event(callback, session, arg, state) -> None:
    if not _guard(callback, session):
        await callback.answer("Access denied.", show_alert=True)
        return
    event_id = None if str(arg) == "0" else int(arg)
    if event_id is not None and event_id not in catalog.events:
        await callback.answer("That event is gone.", show_alert=True)
        return
    raw = await db.characters.find_one({"character_id": session["data"]["character_id"]})
    if not raw:
        await callback.answer("That card is gone.", show_alert=True)
        return
    await apply_character_update(callback.bot, raw, {"event_id": event_id})
    label = "none" if event_id is None else catalog.events[event_id]["name"]
    await audit(callback.from_user.id, "update", f"#{raw['character_id']} event → {label}", character_id=raw["character_id"], event_id=event_id)
    session["data"]["view"] = "main"
    await redraw(callback, session, "Event updated")


@action("update", "doreset")
async def do_reset(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    await callback.answer("Cleaning harems…")
    character_id = int(session["data"]["character_id"])

    async def progress(done, total):
        try:
            await callback.message.edit_caption(caption=f"↺ Cleaning harems… {done}/{total}")
        except Exception:
            pass

    report = await strip_character(character_id, progress)
    await audit(
        callback.from_user.id,
        "update",
        f"reset gathers #{character_id} · {report['copies']} copies · {report['users']} users",
        character_id=character_id,
        **report,
    )
    session["data"]["view"] = "main"
    text, keyboard = await render_update(session)
    try:
        await callback.message.edit_caption(caption=text, reply_markup=keyboard)
    except Exception:
        pass


@action("update", "dodelete")
async def do_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    raw = await db.characters.find_one({"character_id": session["data"]["character_id"]})
    if not raw:
        await callback.answer("Already gone.", show_alert=True)
        return
    await callback.answer("Deleting…")

    async def progress(done, total):
        try:
            await callback.message.edit_caption(caption=f"🗑 Removing from harems… {done}/{total}")
        except Exception:
            pass

    report = await delete_character(callback.bot, raw, progress)
    await audit(
        callback.from_user.id,
        "update",
        f"deleted #{raw['character_id']} {raw['name']} · {report['copies']} copies",
        character_id=raw["character_id"],
        name=raw["name"],
        **report,
    )
    drop(session["token"])
    try:
        await callback.message.edit_caption(
            caption=(
                f"🗑 <b>Deleted</b>  <code>{raw['character_id']}</code>  {esc(raw['name'])}\n"
                f"Stripped {report['copies']} copies from {report['users']} harems."
            ),
            reply_markup=None,
        )
    except Exception:
        pass


@media_sink("update_photo")
async def update_photo(message: Message, state: FSMContext, token: str) -> None:
    found = detect_media(message)
    if not found:
        await message.reply("Send a photo, video, or GIF.")
        return
    await finish(state, message)
    file_type, file_id = found
    thumbnail_source_file_id = detect_thumbnail_file_id(message)
    await _mutate(
        message,
        token,
        {},
        file_id=file_id,
        file_type=file_type,
        thumbnail_source_file_id=thumbnail_source_file_id,
        note="photo",
    )
    await message.reply("🖼 Art replaced. Archive and backup have a new message.")


@text_sink("update_name")
async def update_name(message: Message, state: FSMContext, token: str) -> None:
    name = re.sub(r"\s+", " ", (message.text or "").strip())
    if not name or len(name) > 80:
        await message.reply("Name must be 1–80 characters.")
        return
    await finish(state, message)
    await _mutate(message, token, {"name": name}, note=f"name → {name}")
    await message.reply("✏️ Name updated.")


@text_sink("update_collection")
async def update_collection(message: Message, state: FSMContext, token: str) -> None:
    collection = by_name(catalog.collections, message.text or "")
    if not collection:
        await message.reply(f"No collection named <b>{esc(message.text or '')}</b>. The panel is still open.")
        return
    await finish(state, message)
    await _mutate(message, token, {"collection_id": collection["collection_id"]}, note=f"collection → {collection['name']}")
    await message.reply(f"🎌 Collection is now <b>{esc(collection['name'])}</b>.")
