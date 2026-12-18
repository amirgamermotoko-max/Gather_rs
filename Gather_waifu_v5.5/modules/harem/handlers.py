"""هارم فقط مال خود بازیکن است، حتی اگر روی کس دیگری ریپلای شود."""

from __future__ import annotations

import random

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, Message

import config
from core.catalog import catalog
from core.db import db
from core.formatting import clip, empty_harem_text, filter_empty_text, panel_title
from core.harem_logic import build_groups, pages_from_groups
from core.media import send_character
from core.panels import action, bind, btn, create, markup, renderer
from core.users import ensure_user
from services.cards import owned_items

router = Router(name="harem")


def _pick(user: dict, items: list[dict]) -> dict:
    by_id = {item["character_id"]: item for item in items}
    favs = [by_id[cid] for cid in (user.get("favs") or []) if cid in by_id]
    return random.choice(favs or items)


@renderer("harem")
async def render_harem(session: dict):
    user = await db.users.find_one({"user_id": session["data"]["user_id"]})
    token = session["token"]
    if not user:
        return empty_harem_text(), markup([[btn(token, "✖ Close", "cl")]])
    sort = user.get("sort") or {}
    mode = sort.get("mode") or "recent"
    items = await owned_items(user)
    if not items:
        return empty_harem_text(), markup([[btn(token, "✖ Close", "cl")]])
    owned_map: dict[int, int] = {}
    for item in items:
        owned_map[item["collection_id"]] = owned_map.get(item["collection_id"], 0) + 1
    groups = build_groups(items, mode, sort.get("rarities") or [], sort.get("query"))
    see = InlineKeyboardButton(
        text="♡ See harem",
        switch_inline_query_current_chat=f"{user['user_id']} ",
    )
    if not groups:
        keyboard = markup(
            [
                [btn(token, "↺ Reset filter", "reset")],
                [see],
                [btn(token, "✖ Close", "cl")],
            ]
        )
        return filter_empty_text(), keyboard
    pages = pages_from_groups(groups, catalog.collection_counts, config.HAREM_CAPTION_BUDGET, owned_map)
    page = min(int(session["data"].get("page") or 0), len(pages) - 1)
    session["data"]["page"] = page
    total = len(user.get("harem") or [])
    unique = len({item["character_id"] for item in items})
    head = panel_title("HAREM COLLECTION", "♡") + f"\n├─ 🎴 <b>{total:,}</b> cards  ·  <b>{unique:,}</b> unique\n"
    text = clip(head + pages[page] + f"\n\n╰─ <i>Page {page + 1}/{len(pages)}</i>", 1024)
    nav = []
    if page > 0:
        nav.append(btn(token, "‹ Prev", "pv"))
    if page < len(pages) - 1:
        nav.append(btn(token, "Next ›", "nx"))
    rows = []
    if nav:
        rows.append(nav)
    rows.append([see])
    rows.append([btn(token, "✖ Close", "cl")])
    return text, markup(rows)


@action("harem", "reset")
async def reset_filter(callback, session, arg, state) -> None:
    await db.users.update_one(
        {"user_id": session["actor_id"]},
        {"$set": {"sort": {"mode": "recent", "rarities": [], "query": None}}},
    )
    session["data"]["page"] = 0
    from core.panels import redraw

    await redraw(callback, session, "Filter cleared")


@router.message(Command("harem"))
async def harem_cmd(message: Message) -> None:
    user = await ensure_user(message.from_user)
    items = await owned_items(user)
    if not items:
        await message.reply(empty_harem_text())
        return
    session = create(
        actor_id=message.from_user.id,
        kind="harem",
        data={"user_id": message.from_user.id, "page": 0},
        media=True,
    )
    text, keyboard = await render_harem(session)
    showcase = _pick(user, items)
    sent = await send_character(
        message.bot,
        message.chat.id,
        showcase,
        text,
        reply_markup=keyboard,
        reply_to=message.message_id,
    )
    bind(session, sent, media=True)
