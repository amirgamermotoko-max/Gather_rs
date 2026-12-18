"""کالکشن‌ها با آیدی عددی ذخیره می‌شوند تا کارت‌ها اسم کامل را تکرار نکنند."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.catalog import catalog, collections_sorted
from core.db import db
from core.formatting import clip, esc, panel_title, roster_line
from core.panels import action, bind, btn, create, drop, markup, nav_row, redraw, redraw_token, renderer
from core.perms import gate, has_perm, is_owner
from core.rules import paginate
from core.ui import columns
from core.wizards import ask_text, finish, text_sink
from services.catalog_ops import CatalogError, create_collection, delete_collection, rename_collection

router = Router(name="collection")


def _counts_line(collection_id: int) -> str:
    return str(catalog.collection_counts.get(int(collection_id), 0))


@renderer("addcol")
async def render_add(session: dict):
    name = session["data"]["name"]
    text = (
        "✦ <b>New collection</b> ✦\n\n"
        f"🎌 <b>{esc(name)}</b>\n\n"
        "Cards will store only its number. The name is what players see."
    )
    keyboard = markup(
        [[btn(session["token"], "✅ Add", "yes"), btn(session["token"], "✖ Cancel", "no")]]
    )
    return text, keyboard


@renderer("collection")
async def render_collection(session: dict):
    token = session["token"]
    data = session["data"]
    view = data.get("view") or "list"
    if view == "list":
        data["page_key"] = "page"
        rows_src = collections_sorted()
        chunk, page, pages = paginate(rows_src, int(data.get("page") or 0), 10)
        data["page"] = page
        lines = [panel_title("COLLECTIONS", "🎌"), f"├─ {len(rows_src)} collections", ""]
        if not rows_src:
            lines.append("<i>None yet. /addcollection Name</i>")
        buttons = []
        for doc in chunk:
            count = catalog.collection_counts.get(doc["collection_id"], 0)
            lines.append(f"├─ 🎴 {esc(doc['name'])}  ·  <b>{count}</b> cards")
            buttons.append(btn(token, f"{doc['name'][:22]}"[:28], "open", doc["collection_id"]))
        rows = columns(buttons, 2)
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "✖ Close", "cl")])
        return "\n".join(lines), markup(rows)
    collection = catalog.collections.get(int(data.get("collection_id") or 0))
    if not collection:
        data["view"] = "list"
        return await render_collection(session)
    if view == "cards":
        data["page_key"] = "card_page"
        per_page = 12
        total = await db.characters.count_documents({"collection_id": collection["collection_id"]})
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(int(data.get("card_page") or 0), pages - 1)
        data["card_page"] = page
        cursor = (
            db.characters.find(
                {"collection_id": collection["collection_id"]},
                {"character_id": 1, "name": 1, "rarity_id": 1, "event_id": 1},
            )
            .sort("character_id", 1)
            .skip(page * per_page)
            .limit(per_page)
        )
        lines = [panel_title(collection["name"], "🎴"), f"├─ {total} cards", ""]
        async for doc in cursor:
            rarity = catalog.rarities.get(doc.get("rarity_id"))
            event = catalog.events.get(doc.get("event_id")) if doc.get("event_id") else None
            lines.append(roster_line(doc["character_id"], doc["name"], rarity, event))
        if total == 0:
            lines.append("<i>No cards in this collection yet.</i>")
        lines.append(f"\n<i>Page {page + 1}/{pages}</i>")
        rows = []
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "detail"), btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3800), markup(rows)
    if view == "confirm_delete":
        used = catalog.collection_counts.get(collection["collection_id"], 0)
        text = (
            f"🗑 Delete <b>{esc(collection['name'])}</b>?\n"
            f"Cards still inside: <b>{used}</b>.\n"
            "This only works when the collection is empty, and only the owner can do it."
        )
        rows = [[btn(token, "✅ Delete", "dodelete"), btn(token, "‹ Back", "detail")]]
        return text, markup(rows)
    text = (
        f"{panel_title('COLLECTION DETAILS', '🎌')}\n"
        f"├─ 🎌 <b>{esc(collection['name'])}</b>\n"
        f"├─ 🆔 <code>{collection['collection_id']}</code>\n"
        f"╰─ 🎴 <b>{_counts_line(collection['collection_id'])}</b> cards"
    )
    rows = [
        [btn(token, "✏️ Rename", "rename"), btn(token, "🎴 Card list", "cards")],
        [btn(token, "‹ All collections", "list")],
    ]
    if is_owner(session["actor_id"]):
        rows.append([btn(token, "🗑 Delete", "delete")])
    rows.append([btn(token, "✖ Close", "cl")])
    return text, markup(rows)


@router.message(Command("addcollection"))
async def add_collection(message: Message, command: CommandObject) -> None:
    if not await gate(message, "collection"):
        return
    name = (command.args or "").strip()
    if not name:
        await message.reply("Use /addcollection Genshin Impact.")
        return
    session = create(actor_id=message.from_user.id, kind="addcol", data={"name": name})
    text, keyboard = await render_add(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("addcol", "no")
async def add_no(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Collection was not added.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("addcol", "yes")
async def add_yes(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "collection"):
        await callback.answer("Access denied.", show_alert=True)
        return
    try:
        doc = await create_collection(session["data"]["name"])
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "collection", f"added {doc['name']} #{doc['collection_id']}", collection_id=doc["collection_id"])
    drop(session["token"])
    try:
        await callback.message.edit_text(
            f"✅ <b>{esc(doc['name'])}</b> is collection <code>#{doc['collection_id']}</code>.",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Added")


@router.message(Command("collectionlist"))
async def collection_list(message: Message) -> None:
    if not await gate(message, "collection"):
        return
    session = create(
        actor_id=message.from_user.id,
        kind="collection",
        data={"view": "list", "page": 0, "card_page": 0, "page_key": "page"},
    )
    text, keyboard = await render_collection(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("collection", "open")
async def open_one(callback, session, arg, state) -> None:
    session["data"]["collection_id"] = int(arg)
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("collection", "list")
async def back_list(callback, session, arg, state) -> None:
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("collection", "detail")
async def back_detail(callback, session, arg, state) -> None:
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("collection", "cards")
async def open_cards(callback, session, arg, state) -> None:
    session["data"]["view"] = "cards"
    session["data"]["card_page"] = 0
    session["data"]["page_key"] = "card_page"
    await redraw(callback, session)


@action("collection", "rename")
async def ask_rename(callback, session, arg, state) -> None:
    await ask_text(state, callback.message, session["token"], "col_rename", "✏️ Send the new collection name.")
    await callback.answer()


@action("collection", "delete")
async def ask_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "confirm_delete"
    await redraw(callback, session)


@action("collection", "dodelete")
async def do_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    collection_id = int(session["data"]["collection_id"])
    name = (catalog.collections.get(collection_id) or {}).get("name") or str(collection_id)
    try:
        await delete_collection(collection_id)
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "collection", f"deleted {name} #{collection_id}", collection_id=collection_id)
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session, "Deleted")


@text_sink("col_rename")
async def col_rename(message: Message, state, token: str) -> None:
    from core.panels import SESSIONS

    session = SESSIONS.get(token)
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    try:
        doc = await rename_collection(int(session["data"]["collection_id"]), message.text or "")
    except CatalogError as exc:
        await message.reply(exc.message)
        return
    await audit(message.from_user.id, "collection", f"renamed #{doc['collection_id']} → {doc['name']}", collection_id=doc["collection_id"])
    try:
        await redraw_token(message.bot, token)
    except Exception:
        pass
    await message.reply(f"✅ Renamed to <b>{esc(doc['name'])}</b>.")
