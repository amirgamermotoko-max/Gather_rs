"""ریریتی پویا: وزن دراپ، سقف gather، قفل، محدوده قیمت و ترتیب ارزش."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.catalog import catalog, rarities_sorted
from core.db import db
from core.formatting import badge, clip, esc, panel_title, roster_line
from core.panels import action, bind, btn, create, drop, markup, nav_row, redraw, redraw_token, renderer
from core.perms import gate, has_perm, is_owner
from core.rules import (
    format_brackets,
    paginate,
    parse_drop_rate,
    parse_gather_cap,
    parse_positive_int,
    parse_price_brackets,
)
from core.ui import columns, emoji_from_message
from core.wizards import ask_text, finish, text_sink
from services.catalog_ops import CatalogError, create_rarity, delete_rarity, order_owner, save_rarity

router = Router(name="rarity")


def blank_rarity(name: str = "") -> dict:
    return {
        "name": name,
        "emoji": "✨",
        "custom_emoji_id": None,
        "drop_rate": 0.0,
        "gather_limit": None,
        "drop_locked": False,
        "price_brackets": [],
        "order": None,
    }


def share_text(doc: dict) -> str:
    if doc.get("drop_locked"):
        return "locked"
    rate = float(doc.get("drop_rate") or 0)
    total = rate
    own = doc.get("rarity_id")
    for item in catalog.rarities.values():
        if own is not None and item.get("rarity_id") == own:
            continue
        if item.get("drop_locked"):
            continue
        total += float(item.get("drop_rate") or 0)
    if total <= 0:
        return "0%"
    return f"{(rate / total) * 100:.1f}%"


def describe(doc: dict, cards: int | None = None) -> str:
    cap = doc.get("gather_limit")
    order = doc.get("order")
    lines = [
        panel_title("RARITY DETAILS", "✨"),
        f"├─ {badge(doc)}  <b>{esc(doc.get('name') or 'Unnamed')}</b>",
        f"├─ 🆔 <code>{doc.get('rarity_id') or 'new'}</code>",
        f"├─ № <b>Order:</b> {'not set' if order is None else order}  <i>(1 is rarest)</i>",
        f"├─ 🎲 <b>Weight:</b> {doc.get('drop_rate') or 0}  ·  {share_text(doc)} of open drops",
        f"├─ 📦 <b>Gather cap:</b> {'unlimited' if not cap else cap}",
        f"├─ 🔒 <b>Drop:</b> {'locked' if doc.get('drop_locked') else 'open'}",
        f"╰─ 💰 <b>Prices:</b> {esc(format_brackets(doc.get('price_brackets')))}",
    ]
    if doc.get("custom_emoji_id"):
        lines.append(f"Emoji id  <code>{esc(doc['custom_emoji_id'])}</code>")
    if cards is not None:
        lines.append(f"🎴 <b>Cards</b>  {cards}")
    lines.append("\n<i>Weights are relative. 70 and 30 means 70% / 30% when both are open.</i>")
    return "\n".join(lines)


def _editor_rows(token: str, doc: dict, *, creating: bool, owner: bool) -> list:
    locked = bool(doc.get("drop_locked"))
    rows = [
        [btn(token, "✏️ Name", "name"), btn(token, "😀 Emoji", "emoji")],
        [btn(token, "🎲 Weight", "rate"), btn(token, "📦 Cap", "cap")],
        [btn(token, "💰 Prices", "price"), btn(token, "№ Order", "order")],
        [btn(token, "🔓 Unlock" if locked else "🔒 Lock drop", "lock")],
    ]
    if creating:
        rows.append([btn(token, "✅ Save", "save"), btn(token, "✖ Cancel", "no")])
    else:
        rows.append([btn(token, "🎴 Cards", "cards"), btn(token, "‹ All rarities", "list")])
        if owner:
            rows.append([btn(token, "🗑 Delete", "delete")])
        rows.append([btn(token, "✖ Close", "cl")])
    return rows


@renderer("addrarity")
async def render_new(session: dict):
    doc = session["data"]["draft"]
    text = describe(doc) + "\n\nNothing is written until you save."
    return clip(text, 3900), markup(_editor_rows(session["token"], doc, creating=True, owner=False))


@renderer("rarity")
async def render_rarity(session: dict):
    token = session["token"]
    data = session["data"]
    view = data.get("view") or "list"
    if view == "list":
        data["page_key"] = "page"
        src = rarities_sorted()
        chunk, page, pages = paginate(src, int(data.get("page") or 0), 10)
        data["page"] = page
        lines = [panel_title("RARITY INDEX", "✨"), f"├─ {len(src)} rarities · order 1 is the rarest", ""]
        if not src:
            lines.append("<i>None yet. /addrarity Name</i>")
        buttons = []
        for doc in chunk:
            count = catalog.rarity_counts.get(doc["rarity_id"], 0)
            mark = "🔒 " if doc.get("drop_locked") else ""
            lines.append(
                f"▸ <b>{doc.get('order') or '–'}</b>  {badge(doc)} {esc(doc['name'])}  ·  {count}  ·  {share_text(doc)}"
            )
            buttons.append(btn(token, f"{doc.get('order') or '–'} {doc.get('emoji') or ''} {doc['name']}"[:28], "open", doc["rarity_id"]))
        rows = columns(buttons, 2)
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3900), markup(rows)
    rarity = catalog.rarities.get(int(data.get("rarity_id") or 0))
    if not rarity:
        data["view"] = "list"
        return await render_rarity(session)
    if view == "cards":
        data["page_key"] = "card_page"
        per_page = 12
        total = await db.characters.count_documents({"rarity_id": rarity["rarity_id"]})
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(int(data.get("card_page") or 0), pages - 1)
        data["card_page"] = page
        cursor = (
            db.characters.find(
                {"rarity_id": rarity["rarity_id"]},
                {"character_id": 1, "name": 1, "rarity_id": 1, "event_id": 1},
            )
            .sort("character_id", 1)
            .skip(page * per_page)
            .limit(per_page)
        )
        lines = [panel_title(rarity["name"], "✨"), f"├─ {total} cards", ""]
        async for doc in cursor:
            event = catalog.events.get(doc.get("event_id")) if doc.get("event_id") else None
            lines.append(roster_line(doc["character_id"], doc["name"], rarity, event))
        if total == 0:
            lines.append("<i>No cards on this rarity.</i>")
        lines.append(f"\n<i>Page {page + 1}/{pages}</i>")
        rows = []
        nav = nav_row(token, page, pages)
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "detail"), btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3800), markup(rows)
    if view == "confirm_delete":
        used = catalog.rarity_counts.get(rarity["rarity_id"], 0)
        text = (
            f"🗑 Delete {badge(rarity)} <b>{esc(rarity['name'])}</b>?\n"
            f"Cards still using it: <b>{used}</b>. Empty it first. Owner only."
        )
        return text, markup([[btn(token, "✅ Delete", "dodelete"), btn(token, "‹ Back", "detail")]])
    cards = catalog.rarity_counts.get(rarity["rarity_id"], 0)
    text = describe(rarity, cards)
    return clip(text, 3900), markup(_editor_rows(token, rarity, creating=False, owner=is_owner(session["actor_id"])))


async def _prompt(callback, session, state, purpose: str, prompt: str) -> None:
    await ask_text(state, callback.message, session["token"], purpose, prompt)
    await callback.answer()


@router.message(Command("addrarity"))
async def add_rarity(message: Message, command: CommandObject) -> None:
    if not await gate(message, "rarity"):
        return
    session = create(
        actor_id=message.from_user.id,
        kind="addrarity",
        data={"draft": blank_rarity((command.args or "").strip())},
    )
    text, keyboard = await render_new(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@router.message(Command("raritylist"))
async def rarity_list(message: Message) -> None:
    if not await gate(message, "rarity"):
        return
    session = create(
        actor_id=message.from_user.id,
        kind="rarity",
        data={"view": "list", "page": 0, "card_page": 0, "page_key": "page"},
    )
    text, keyboard = await render_rarity(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


def _permitted(user_id: int) -> bool:
    return has_perm(user_id, "rarity")


@action("addrarity", "name")
async def new_name(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_name", "✏️ Send the rarity name.")


@action("addrarity", "emoji")
async def new_emoji(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_emoji", "😀 Send an emoji, a premium emoji, or a custom emoji id.")


@action("addrarity", "rate")
async def new_rate(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_rate", "🎲 Send the drop weight. Example: <code>70</code> or <code>2.5</code>.")


@action("addrarity", "cap")
async def new_cap(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_cap", "📦 Send a gather cap, like <code>30</code>, or <code>none</code> for unlimited.")


@action("addrarity", "price")
async def new_price(callback, session, arg, state) -> None:
    await _prompt(
        callback,
        session,
        state,
        "rarity_price",
        "💰 Send price bands.\n"
        "<code>0 to 3 | 500 to 800 | 4 to 15 | 400 to 700</code>\n"
        "Pairs are gather-range, then price-range.",
    )


@action("addrarity", "order")
async def new_order(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_order", "№ Send the order number. <b>1</b> is the most valuable.")


@action("addrarity", "lock")
async def new_lock(callback, session, arg, state) -> None:
    session["data"]["draft"]["drop_locked"] = not session["data"]["draft"].get("drop_locked")
    await redraw(callback, session)


@action("addrarity", "no")
async def new_cancel(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Rarity discarded.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("addrarity", "save")
async def new_save(callback, session, arg, state) -> None:
    if not _permitted(callback.from_user.id):
        await callback.answer("Access denied.", show_alert=True)
        return
    try:
        doc = await create_rarity(session["data"]["draft"])
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "rarity", f"added {doc['name']} #{doc['rarity_id']}", rarity_id=doc["rarity_id"])
    drop(session["token"])
    try:
        await callback.message.edit_text(
            f"✅ Rarity saved.\n{badge(doc)} <b>{esc(doc['name'])}</b>  ·  order {doc['order']}",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Saved")


@action("rarity", "open")
async def open_one(callback, session, arg, state) -> None:
    session["data"]["rarity_id"] = int(arg)
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("rarity", "list")
async def to_list(callback, session, arg, state) -> None:
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("rarity", "detail")
async def to_detail(callback, session, arg, state) -> None:
    session["data"]["view"] = "detail"
    session["data"]["page_key"] = "page"
    await redraw(callback, session)


@action("rarity", "cards")
async def to_cards(callback, session, arg, state) -> None:
    session["data"]["view"] = "cards"
    session["data"]["card_page"] = 0
    session["data"]["page_key"] = "card_page"
    await redraw(callback, session)


@action("rarity", "name")
async def edit_name(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_name", "✏️ Send the new rarity name.")


@action("rarity", "emoji")
async def edit_emoji(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_emoji", "😀 Send an emoji, a premium emoji, or a custom emoji id.")


@action("rarity", "rate")
async def edit_rate(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_rate", "🎲 Send the new drop weight.")


@action("rarity", "cap")
async def edit_cap(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_cap", "📦 Send a cap like <code>30</code>, or <code>none</code>.")


@action("rarity", "price")
async def edit_price(callback, session, arg, state) -> None:
    await _prompt(
        callback,
        session,
        state,
        "rarity_price",
        "💰 Send the full price bands again.\n<code>0 to 3 | 500 to 800 | 4 to 15 | 400 to 700</code>",
    )


@action("rarity", "order")
async def edit_order(callback, session, arg, state) -> None:
    await _prompt(callback, session, state, "rarity_order", "№ Send the new order. 1 is the most valuable.")


@action("rarity", "lock")
async def edit_lock(callback, session, arg, state) -> None:
    if not _permitted(callback.from_user.id):
        await callback.answer("Access denied.", show_alert=True)
        return
    current = catalog.rarities.get(int(session["data"].get("rarity_id") or 0))
    if not current:
        await callback.answer("That rarity is gone.", show_alert=True)
        return
    draft = dict(current)
    draft["drop_locked"] = not current.get("drop_locked")
    try:
        await save_rarity(current["rarity_id"], draft)
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    word = "locked" if draft["drop_locked"] else "open"
    await audit(callback.from_user.id, "rarity", f"#{current['rarity_id']} drop {word}", rarity_id=current["rarity_id"])
    await redraw(callback, session, f"Drop {word}")


@action("rarity", "delete")
async def ask_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "confirm_delete"
    await redraw(callback, session)


@action("rarity", "dodelete")
async def do_delete(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    rarity_id = int(session["data"]["rarity_id"])
    name = (catalog.rarities.get(rarity_id) or {}).get("name") or str(rarity_id)
    try:
        await delete_rarity(rarity_id)
    except CatalogError as exc:
        await callback.answer(exc.message, show_alert=True)
        return
    await audit(callback.from_user.id, "rarity", f"deleted {name} #{rarity_id}", rarity_id=rarity_id)
    session["data"]["view"] = "list"
    session["data"]["page_key"] = "page"
    await redraw(callback, session, "Deleted")


def _live(token: str):
    from core.panels import SESSIONS

    return SESSIONS.get(token)


async def _apply_edit(message: Message, token: str, **fields) -> bool:
    session = _live(token)
    if not session or session["kind"] != "rarity":
        await message.reply("That rarity panel expired.")
        return False
    current = catalog.rarities.get(int(session["data"].get("rarity_id") or 0))
    if not current:
        await message.reply("That rarity is gone.")
        return False
    draft = dict(current)
    draft.update(fields)
    try:
        await save_rarity(current["rarity_id"], draft)
    except CatalogError as exc:
        await message.reply(exc.message)
        return False
    await audit(message.from_user.id, "rarity", f"edited #{current['rarity_id']} {current['name']}", rarity_id=current["rarity_id"])
    try:
        await redraw_token(message.bot, token)
    except Exception as exc:
        await message.reply(f"Saved, but the panel didn't refresh: {esc(exc)}")
    return True


@text_sink("rarity_name")
async def on_name(message: Message, state, token: str) -> None:
    session = _live(token)
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    name = (message.text or "").strip()
    if session["kind"] == "addrarity":
        session["data"]["draft"]["name"] = name
        await redraw_token(message.bot, token)
        return
    await _apply_edit(message, token, name=name)


@text_sink("rarity_emoji")
async def on_emoji(message: Message, state, token: str) -> None:
    session = _live(token)
    emoji, custom = emoji_from_message(message)
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    if session["kind"] == "addrarity":
        session["data"]["draft"]["emoji"] = emoji
        session["data"]["draft"]["custom_emoji_id"] = custom
        try:
            await redraw_token(message.bot, token)
        except Exception as exc:
            await message.reply(f"Preview failed: {esc(exc)}")
        return
    await _apply_edit(message, token, emoji=emoji, custom_emoji_id=custom)


@text_sink("rarity_rate")
async def on_rate(message: Message, state, token: str) -> None:
    session = _live(token)
    rate = parse_drop_rate(message.text or "")
    if rate is None:
        await message.reply("Send a number, like <code>40</code> or <code>2.5</code>.")
        return
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    if session["kind"] == "addrarity":
        session["data"]["draft"]["drop_rate"] = rate
        await redraw_token(message.bot, token)
        return
    await _apply_edit(message, token, drop_rate=rate)


@text_sink("rarity_cap")
async def on_cap(message: Message, state, token: str) -> None:
    session = _live(token)
    cap = parse_gather_cap(message.text or "")
    if cap == "bad":
        await message.reply("Send <code>30</code> or <code>none</code>.")
        return
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    if session["kind"] == "addrarity":
        session["data"]["draft"]["gather_limit"] = cap
        await redraw_token(message.bot, token)
        return
    await _apply_edit(message, token, gather_limit=cap)


@text_sink("rarity_price")
async def on_price(message: Message, state, token: str) -> None:
    session = _live(token)
    brackets = parse_price_brackets(message.text or "")
    if not brackets:
        await message.reply("I couldn't read that. Example:\n<code>0 to 3 | 500 to 800 | 4 to 15 | 400 to 700</code>")
        return
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    if session["kind"] == "addrarity":
        session["data"]["draft"]["price_brackets"] = brackets
        await redraw_token(message.bot, token)
        return
    await _apply_edit(message, token, price_brackets=brackets)


@text_sink("rarity_order")
async def on_order(message: Message, state, token: str) -> None:
    session = _live(token)
    order = parse_positive_int(message.text or "", minimum=1, maximum=99)
    if order is None:
        await message.reply("Send a whole number from 1 to 99.")
        return
    except_id = None
    if session and session["kind"] == "rarity":
        except_id = int(session["data"].get("rarity_id") or 0) or None
    taken = order_owner(order, except_id)
    if taken:
        await message.reply(f"Order <b>{order}</b> already belongs to <b>{esc(taken['name'])}</b>.")
        return
    await finish(state, message)
    if not session:
        await message.reply("That panel expired.")
        return
    if session["kind"] == "addrarity":
        session["data"]["draft"]["order"] = order
        await redraw_token(message.bot, token)
        return
    await _apply_edit(message, token, order=order)
