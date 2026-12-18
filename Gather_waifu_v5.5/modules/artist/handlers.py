"""Manage registered artists and browse their contribution history."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.db import db
from core.formatting import clip, esc, panel_title
from core.panels import action, bind, btn, create, markup, redraw, renderer
from core.perms import gate, has_perm
from core.timeutils import fmt_stamp
from services.artists import register_artist
from services.cards import decorate

router = Router(name="artist")
_PAGE_SIZE = 8


def _guard(callback) -> bool:
    return has_perm(callback.from_user.id, "artist")


@router.message(Command("addartist"))
async def add_artist(message: Message, command: CommandObject) -> None:
    if not await gate(message, "artist"):
        return
    parts = (command.args or "").strip().split(maxsplit=1)
    if not parts or not parts[0].isdigit() or int(parts[0]) <= 0:
        await message.reply("Use /addartist user-id [artist name]. If the name is omitted, the saved first name is used.")
        return
    user_id = int(parts[0])
    try:
        doc = await register_artist(user_id, parts[1] if len(parts) > 1 else None, message.from_user.id)
    except ValueError as exc:
        await message.reply(esc(str(exc)))
        return
    await audit(message.from_user.id, "artist", f"registered {user_id} as {doc['name']}", artist_id=user_id, artist_name=doc["name"])
    await message.reply(
        f"✅ <b>Artist registered.</b>\n"
        f"├─ Name: <b>{esc(doc['name'])}</b>\n"
        f"╰─ User ID: <code>{user_id}</code>"
    )


@renderer("artistlist")
async def render_artistlist(session: dict):
    token, data = session["token"], session["data"]
    if data.get("view") == "detail":
        user_id = int(data["artist_id"])
        artist = await db.artists.find_one({"user_id": user_id})
        if not artist:
            data["view"] = "list"
            return await render_artistlist(session)
        page = max(0, int(data.get("page") or 0))
        total = await db.characters.count_documents({"artist_id": user_id})
        docs = await db.characters.find({"artist_id": user_id}).sort("created_at", -1).skip(page * _PAGE_SIZE).limit(_PAGE_SIZE).to_list(_PAGE_SIZE)
        lines = [
            f"{panel_title('ARTIST HISTORY', '🎨')}",
            f"├─ <b>{esc(artist.get('name') or user_id)}</b>",
            f"├─ User ID: <code>{user_id}</code>",
            f"├─ Archived cards: <b>{total:,}</b>",
            f"╰─ Registered: {fmt_stamp(artist.get('created_at'))}",
            "",
        ]
        for raw in docs:
            view = decorate(raw)
            rarity = (view.get("rarity") or {}).get("name") or "Unknown"
            event = (view.get("event") or {}).get("name") if view.get("event") else None
            suffix = f" · {esc(event)}" if event else ""
            lines.append(f"{int(view['character_id'])} | {esc(view['name'])} · {esc(view['collection_name'])} | {esc(rarity)}{suffix}")
        if not docs:
            lines.append("No archived cards are attributed to this artist yet.")
        pages = max(1, (total + _PAGE_SIZE - 1) // _PAGE_SIZE)
        rows = []
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "prev"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "next"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back to artists", "back"), btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3900), markup(rows)

    page = max(0, int(data.get("page") or 0))
    total = await db.artists.count_documents({})
    docs = await db.artists.find({}).sort("name", 1).skip(page * _PAGE_SIZE).limit(_PAGE_SIZE).to_list(_PAGE_SIZE)
    lines = [f"{panel_title('KNOWN ARTISTS', '🎨')}", f"├─ Registered artists: <b>{total:,}</b>", ""]
    rows = []
    for artist in docs:
        count = await db.characters.count_documents({"artist_id": int(artist["user_id"])})
        name = str(artist.get("name") or artist["user_id"])
        lines.append(f"├─ <b>{esc(name)}</b> · {count:,} archived cards · <code>{int(artist['user_id'])}</code>")
        rows.append([btn(token, f"🎨 {name}"[:30], "open", int(artist["user_id"]))])
    if not docs:
        lines.append("╰─ No artists registered yet. Use /addartist user-id [name].")
    pages = max(1, (total + _PAGE_SIZE - 1) // _PAGE_SIZE)
    nav = []
    if page > 0:
        nav.append(btn(token, "‹ Prev", "prev"))
    if page < pages - 1:
        nav.append(btn(token, "Next ›", "next"))
    if nav:
        rows.append(nav)
    rows.append([btn(token, "✖ Close", "cl")])
    return clip("\n".join(lines), 3900), markup(rows)


@router.message(Command("artistlist"))
async def artist_list(message: Message) -> None:
    if not await gate(message, "artist"):
        return
    session = create(actor_id=message.from_user.id, kind="artistlist", data={"view": "list", "page": 0})
    text, keyboard = await render_artistlist(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("artistlist", "open")
async def artist_open(callback, session, arg, state) -> None:
    if not _guard(callback):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"].update({"view": "detail", "artist_id": int(arg), "page": 0})
    await redraw(callback, session)


@action("artistlist", "back")
async def artist_back(callback, session, arg, state) -> None:
    if not _guard(callback):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"].update({"view": "list", "page": 0})
    await redraw(callback, session)


@action("artistlist", "prev")
async def artist_prev(callback, session, arg, state) -> None:
    if not _guard(callback):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"]["page"] = max(0, int(session["data"].get("page") or 0) - 1)
    await redraw(callback, session)


@action("artistlist", "next")
async def artist_next(callback, session, arg, state) -> None:
    if not _guard(callback):
        await callback.answer("Access denied.", show_alert=True)
        return
    session["data"]["page"] = int(session["data"].get("page") or 0) + 1
    await redraw(callback, session)
