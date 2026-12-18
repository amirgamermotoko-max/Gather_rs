"""ایونت پویا. اموجی معمولی یا custom emoji id هر دو قبول می‌شود."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.catalog import catalog, events_sorted
from core.db import db
from core.formatting import badge, clip, esc, panel_title, roster_line
from core.panels import action, bind, btn, create, drop, markup, nav_row, redraw, redraw_token, renderer
from core.perms import gate, has_perm, is_owner
from core.rules import paginate
from core.ui import columns, emoji_from_message
from core.wizards import ask_text, finish, text_sink
from services.catalog_ops import CatalogError, create_event, delete_event, patch_event

router = Router(name="event")


def _draft(name: str) -> dict:
    return {"name": name, "emoji": "✨", "custom_emoji_id": None, "drop_locked": False}


def _body(doc: dict, cards: int | None = None) -> str:
    lock = "locked" if doc.get("drop_locked") else "open"
    lines = [
        panel_title("EVENT DETAILS", "🎭"),
        f"├─ {badge(doc)}  <b>{esc(doc.get('name') or 'Unnamed')}</b>",
        f"├─ 🆔 <code>{doc.get('event_id') or 'new'}</code>",
        f"╰─ Drop status: <b>{lock}</b>",
    ]
    if doc.get("custom_emoji_id"):
        lines.append(f"Emoji id  <code>{esc(doc['custom_emoji_id'])}</code>")
    if cards is not None:
        lines.append(f"🎴 <b>Cards</b>  {cards}")
    return "\n".join(lines)


@renderer("addevent")
async def render_new(session: dict):
    token = session["token"]
    text = _body(session["data"]["draft"]) + "\n\nNothing is saved until you confirm."
    locked = session["data"]["draft"].get("drop_locked")
    keyboard = markup(
        [
            [btn(token, "✏️ Name", "name"), btn(token, "😀 Emoji", "emoji")],
            [btn(token, "🔓 Unlock drop" if locked else "🔒 Lock drop", "lock")],
            [btn(token, "✅ Save", "save"), btn(token, "✖ Cancel", "no")],
        ]
    )
    return text, keyboard


@renderer("event")
async def render_event(session: dict):
    token = session["token"]
    data = session["data"]
    view = data.get("view") or "list"
    if view == "list":
        data["page_key"] = "page"
        src = events_sorted()
        chunk, page, pages = paginate(src, int(data.get("page") or 0), 10)
        data["page"] = page
        lines = [panel_title("EVENT ARCHIVE", "🎭"), f"├─ {len(src)} events", ""]
        if not src:
            lines.append("<i>None yet. /addevent Name</i>")
        buttons = []
        for doc in chunk:
            mark = "🔒 " if doc.get("drop_locked") else ""
            lines.append(f"├─ {badge(doc)} {esc(doc['name'])}")
            buttons.append(btn(token, f"{mark}{doc.get('emoji') or ''} {doc['name']}"[:28], "open", doc["event_id"]))
        rows = columns(buttons, 2)
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "✖ Close", "cl")])
        return "\n".join(lines), markup(rows)
    event = catalog.events.get(int(data.get("event_id") or 0))
    if not event:
        data["view"] = "list"
        return await render_event(session)
    if view == "cards":
        data["page_key"] = "card_page"
        per_page = 12
        total = await db.characters.count_documents({"event_id": event["event_id"]})
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(int(data.get("card_page") or 0), pages - 1)
        data["card_page"] = page
        cursor = (
            db.characters.find(
                {"event_id": event["event_id"]},
                {"character_id": 1, "name": 1, "rarity_id": 1, "event_id": 1},
            )
            .sort("character_id", 1)
            .skip(page * per_page)
            .limit(per_page)
        )
        lines = [panel_title(event["name"], "🎭"), f"├─ {total} cards", ""]
        async for doc in cursor:
            rarity = catalog.rarities.get(doc.get("rarity_id"))
            lines.append(roster_line(doc["character_id"], doc["name"], rarity, event))
        if total == 0:
            lines.append("<i>No cards use this event.</i>")
        lines.append(f"\n<i>Page {page + 1}/{pages}</i>")
        rows = []
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "detail"), btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3800), markup(rows)
    if view == "confirm_delete":
        total = await db.characters.count_documents({"event_id": event["event_id"]})
        text = (
            f"🗑 Delete {badge(event)} <b>{esc(event['name'])}</b>?\n"
            f"{total} cards will become eventless. Only the owner can confirm."
        )
        rows = [[btn(token, "✅ Delete", "dodelete"), btn(token, "‹ Back", "detail")]]
        return text, markup(rows)
    total = await db.characters.count_documents({"event_id": event["event_id"]})
    text = _body(event, total)
    locked = bool(event.get("drop_locked"))
    rows = [
        [btn(token, "✏️ Name", "name"), btn(token, "😀 Emoji", "emoji")],
        [btn(token, "🔓 Unlock drop" if locked else "🔒 Lock drop", "lock")],
        [btn(token, "🎴 Cards", "cards"), btn(token, "‹ All events", "list")],
    ]
    if is_owner(session["actor_id"]):
        rows.append([btn(token, "🗑 Delete", "delete")])
    rows.append([btn(token, "✖ Close", "cl")])
    return text, markup(rows)


@router.message(Command("addevent"))
async def add_event(message: Message, command: CommandObject) -> None:
    if not await gate(message, "event"):
        return
    name = (command.args or "").strip()
    if not name:
        await message.reply("Use /addevent Halloween Night.")
        return
    session = create(actor_id=message.from_user.id, kind="addevent", data={"draft": _draft(name)})
    text, keyboard = await render_new(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@router.message(Command("eventlist"))
async def event_list(message: Message) -> None:
    if not await gate(message, "event"):
        return
    session = create(
        actor_id=message.from_user.id,
        kind="event",
        data={"view": "list", "page": 0, "card_page": 0, "page_key": "page"},
    )
    text, keyboard = await render_event(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


async def _alive(callback, token_kind: str) -> bool:
    if has_perm(callback.from_user.id, "event"):
        return True
    await callback.answer("Access denied.", show_alert=True)
    return False


@action("addevent", "name")
async def new_name(callback, session, arg, state) -> None:
    await ask_text(state, callback.message, session["token"], "event_name", "✏️ Send the event name.")
    await callback.answer()


@action("addevent", "emoji")
async def new_emoji(callback, session, arg, state) -> None:
    await ask_text(
        state,
        callback.message,
        session["token"],
        "event_emoji",
        "😀 Send an emoji, a premium emoji, or a numeric <code>custom_emoji_id</code>.",
    )
    await callback.answer()


@action("addevent", "lock")
async def new_lock(callback, session, arg, state) -> None:
    session["data"]["draft"]["drop_locked"] = not session["data"]["draft"].get("drop_locked")
    await redraw(callback, session)


@action("addevent", "no")
async def new_cancel(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Event discarded.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("addevent", "save")
async def new_save(callback, session, arg, state) -> None:
    if not await _alive(callback, "addevent"):
        return
    draft = session["data"]["draft"]
    try:
        doc = await create_event(draft["name"], draft.get("emoji") or "✨", draft.get("custom_emoji_id"))
        if draft.get("drop_locked"):
            doc = await patch_event(doc["event_id"], drop_locked=True)
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "event", f"added {doc['name']} #{doc['event_id']}", event_id=doc["event_id"])
    drop(session["token"])
    try:
        await callback.message.edit_text(
            f"✅ Event saved.\n{badge(doc)} <b>{esc(doc['name'])}</b>  <code>#{doc['event_id']}</code>",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Saved")


@action("event", "open")
async def open_event(callback, session, arg, state) -> None:
    session["data"]["event_id"] = int(arg)
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("event", "list")
async def to_list(callback, session, arg, state) -> None:
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("event", "detail")
async def to_detail(callback, session, arg, state) -> None:
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("event", "cards")
async def to_cards(callback, session, arg, state) -> None:
    session["data"]["view"] = "cards"
    session["data"]["card_page"] = 0
    session["data"]["page_key"] = "card_page"
    await redraw(callback, session)


@action("event", "name")
async def edit_name(callback, session, arg, state) -> None:
    await ask_text(state, callback.message, session["token"], "event_name", "✏️ Send the new event name.")
    await callback.answer()


@action("event", "emoji")
async def edit_emoji(callback, session, arg, state) -> None:
    await ask_text(
        state,
        callback.message,
        session["token"],
        "event_emoji",
        "😀 Send an emoji, a premium emoji, or a numeric custom emoji id.",
    )
    await callback.answer()


@action("event", "lock")
async def edit_lock(callback, session, arg, state) -> None:
    if not await _alive(callback, "event"):
        return
    event = catalog.events.get(int(session["data"]["event_id"]))
    if not event:
        await callback.answer("That event is gone.", show_alert=True)
        return
    try:
        await patch_event(event["event_id"], drop_locked=not event.get("drop_locked"))
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    state_word = "locked" if not event.get("drop_locked") else "open"
    # patch already flipped the dict in place, so read the new value
    state_word = "locked" if catalog.events[event["event_id"]].get("drop_locked") else "open"
    await audit(callback.from_user.id, "event", f"#{event['event_id']} drop {state_word}", event_id=event["event_id"])
    await redraw(callback, session, f"Drop {state_word}")


@action("event", "delete")
async def ask_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "confirm_delete"
    await redraw(callback, session)


@action("event", "dodelete")
async def do_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    event_id = int(session["data"]["event_id"])
    name = (catalog.events.get(event_id) or {}).get("name") or str(event_id)
    try:
        detached = await delete_event(event_id)
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "event", f"deleted {name} #{event_id} · {detached} cards", event_id=event_id)
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session, "Deleted")


def _session_for(token: str):
    from core.panels import SESSIONS

    return SESSIONS.get(token)


@text_sink("event_name")
async def on_name(message: Message, state, token: str) -> None:
    session = _session_for(token)
    if not session:
        await finish(state, message)
        await message.reply("That panel expired.")
        return
    await finish(state, message)
    if session["kind"] == "addevent":
        session["data"]["draft"]["name"] = (message.text or "").strip()
    else:
        try:
            await patch_event(int(session["data"]["event_id"]), name=message.text or "")
        except CatalogError as exc:
            await message.reply(exc.message)
            return
        await audit(message.from_user.id, "event", f"renamed #{session['data']['event_id']}", event_id=session["data"]["event_id"])
    try:
        await redraw_token(message.bot, token)
    except Exception:
        await message.reply("Saved. Reopen the list if the panel didn't refresh.")
        return
    await message.reply("✏️ Name updated on the panel.")


@text_sink("event_emoji")
async def on_emoji(message: Message, state, token: str) -> None:
    session = _session_for(token)
    if not session:
        await finish(state, message)
        await message.reply("That panel expired.")
        return
    emoji, custom = emoji_from_message(message)
    await finish(state, message)
    if session["kind"] == "addevent":
        session["data"]["draft"]["emoji"] = emoji
        session["data"]["draft"]["custom_emoji_id"] = custom
    else:
        try:
            await patch_event(int(session["data"]["event_id"]), emoji=emoji, custom_emoji_id=custom)
        except CatalogError as exc:
            await message.reply(exc.message)
            return
        await audit(message.from_user.id, "event", f"emoji #{session['data']['event_id']}", event_id=session["data"]["event_id"])
    try:
        await redraw_token(message.bot, token)
    except Exception as exc:
        await message.reply(f"Emoji saved, but the preview failed: {esc(exc)}")
        return
    await message.reply("😀 Emoji updated. Check the preview on the panel.")
