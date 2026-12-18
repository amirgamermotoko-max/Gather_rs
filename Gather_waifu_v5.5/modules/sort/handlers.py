"""فقط یک فیلتر در هر لحظه. پیش‌فرض، تازه‌ترین کارت‌هاست."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.catalog import rarities_sorted
from core.db import db
from core.formatting import badge, esc, panel_title
from core.panels import action, bind, btn, create, markup, redraw, renderer
from core.rules import paginate
from core.users import ensure_user
from core.wizards import ask_text, finish, text_sink
from services.cards import owned_items
from core.harem_logic import build_groups

router = Router(name="sort")

MODES = {
    "recent": "Recent gathers",
    "anime": "Collection name A → Z",
    "rarity": "Chosen rarities",
    "character": "One character",
}


def _sort_doc(mode: str, rarities: list[int] | None = None, query: str | None = None) -> dict:
    return {"mode": mode, "rarities": rarities or [], "query": query}


async def _save(user_id: int, doc: dict) -> None:
    await db.users.update_one({"user_id": user_id}, {"$set": {"sort": doc}})


@renderer("sort")
async def render_sort(session: dict):
    user = await db.users.find_one({"user_id": session["actor_id"]}, {"sort": 1})
    current = (user or {}).get("sort") or _sort_doc("recent")
    token = session["token"]
    view = session["data"].get("view") or "main"
    if view == "rarity":
        rows_src = rarities_sorted()
        chosen = set(session["data"].get("sel") or [])
        chunk, page, pages = paginate(rows_src, int(session["data"].get("page") or 0), 8)
        session["data"]["page"] = page
        lines = [panel_title("VISIBLE RARITIES", "✨"), ""]
        keyboard_rows = []
        pair = []
        for rarity in chunk:
            mark = "✅" if rarity["rarity_id"] in chosen else "✖️"
            pair.append(btn(token, f"{mark} {rarity['name']}"[:30], "tg", rarity["rarity_id"]))
            if len(pair) == 2:
                keyboard_rows.append(pair)
                pair = []
        if pair:
            keyboard_rows.append(pair)
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "pv"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "nx"))
        if nav:
            keyboard_rows.append(nav)
        keyboard_rows.append([btn(token, "✅ Save", "save"), btn(token, "‹ Back", "back")])
        lines.append(f"<i>{len(chosen)} selected · page {page + 1}/{pages}</i>")
        return "\n".join(lines), markup(keyboard_rows)

    query = current.get("query") or "—"
    text = (
        f"{panel_title('HAREM DISPLAY', '🎛️')}\n"
        f"├─ ⚙️ <b>Mode:</b> {esc(MODES.get(current.get('mode'), 'Recent gathers'))}\n"
        f"├─ 🎯 <b>Character filter:</b> <code>{esc(query)}</code>\n\n"
        "╰─ One mode at a time · rarity filters keep cards within their collections."
    )
    if session["data"].get("note"):
        text += f"\n\n✦ {esc(session['data']['note'])}"
    keyboard = markup(
        [
            [btn(token, "🎌 Anime name", "anime"), btn(token, "✨ Rarity", "rarity")],
            [btn(token, "🕐 Recent", "recent"), btn(token, "🎯 Character", "character")],
            [btn(token, "↺ Reset", "reset"), btn(token, "✖ Close", "cl")],
        ]
    )
    return text, keyboard


@action("sort", "anime")
async def set_anime(callback, session, arg, state) -> None:
    await _save(session["actor_id"], _sort_doc("anime"))
    session["data"]["view"] = "main"
    session["data"]["note"] = "Ordered by collection name."
    await redraw(callback, session)


@action("sort", "recent")
async def set_recent(callback, session, arg, state) -> None:
    await _save(session["actor_id"], _sort_doc("recent"))
    session["data"]["view"] = "main"
    session["data"]["note"] = "Newest gathers come first."
    await redraw(callback, session)


@action("sort", "reset")
async def set_reset(callback, session, arg, state) -> None:
    await _save(session["actor_id"], _sort_doc("recent"))
    session["data"]["view"] = "main"
    session["data"]["note"] = "Back to the default."
    await redraw(callback, session)


@action("sort", "rarity")
async def open_rarity(callback, session, arg, state) -> None:
    user = await db.users.find_one({"user_id": session["actor_id"]}, {"sort": 1})
    current = (user or {}).get("sort") or {}
    if current.get("mode") == "rarity" and current.get("rarities"):
        session["data"]["sel"] = list(current["rarities"])
    else:
        session["data"]["sel"] = [rarity["rarity_id"] for rarity in rarities_sorted()]
    session["data"]["view"] = "rarity"
    session["data"]["page"] = 0
    await redraw(callback, session)


@action("sort", "tg")
async def toggle(callback, session, arg, state) -> None:
    selected = set(session["data"].get("sel") or [])
    rarity_id = int(arg)
    if rarity_id in selected:
        selected.remove(rarity_id)
    else:
        selected.add(rarity_id)
    session["data"]["sel"] = list(selected)
    await redraw(callback, session)


@action("sort", "save")
async def save_rarity(callback, session, arg, state) -> None:
    await _save(session["actor_id"], _sort_doc("rarity", list(session["data"].get("sel") or [])))
    session["data"]["view"] = "main"
    session["data"]["note"] = "Rarity filter saved."
    await redraw(callback, session)


@action("sort", "back")
async def back(callback, session, arg, state) -> None:
    session["data"]["view"] = "main"
    await redraw(callback, session)


@action("sort", "character")
async def ask_character(callback, session, arg, state) -> None:
    await ask_text(
        state,
        callback.message,
        session["token"],
        "sort_query",
        "🎯 Send the character name you want the harem to focus on.",
    )
    await callback.answer()


@text_sink("sort_query")
async def sort_query(message: Message, state, token: str) -> None:
    from core.panels import SESSIONS, edit_bound

    session = SESSIONS.get(token)
    user = await ensure_user(message.from_user)
    items = await owned_items(user)
    groups = build_groups(items, "character", [], message.text)
    await finish(state, message)
    if not groups:
        await message.reply("You don't own a character by that name.")
        return
    await _save(message.from_user.id, _sort_doc("character", query=message.text.strip()))
    if session:
        session["data"]["view"] = "main"
        session["data"]["note"] = f"Focused on {message.text.strip()}."
        text, keyboard = await render_sort(session)
        try:
            await edit_bound(message.bot, session, text, keyboard)
        except Exception:
            pass
    await message.reply("🎯 Filter saved. Open /harem to see just that character.")


@router.message(Command("sort"))
async def sort_cmd(message: Message) -> None:
    await ensure_user(message.from_user)
    session = create(actor_id=message.from_user.id, kind="sort", data={"view": "main", "page": 0})
    text, keyboard = await render_sort(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


_ = badge
