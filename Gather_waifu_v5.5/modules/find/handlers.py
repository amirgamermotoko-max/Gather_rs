"""Approximate character search with one name-level inline handoff."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardButton, Message

import config
from core.catalog import catalog
from core.db import db
from core.formatting import badge, clip, esc, panel_title, user_link
from core.panels import action, bind, btn, create, drop, markup, redraw, renderer
from core.perms import is_owner
from services.cards import decorate

router = Router(name="find")


async def _find_owner_link(bot) -> str:
    try:
        owner = await bot.get_chat(int(config.OWNER_ID))
        name = " ".join(part for part in (getattr(owner, "first_name", None) or "Owner", getattr(owner, "last_name", None) or "") if part)
    except Exception:
        name = "the owner"
    return user_link(int(config.OWNER_ID), name)


async def _cards_for_candidate(candidate: dict) -> list[dict]:
    docs = await db.characters.find(
        {
            "name_lower": candidate["name_lower"],
            "collection_id": int(candidate["collection_id"]),
        }
    ).sort("character_id", 1).limit(100).to_list(100)
    return [decorate(doc) for doc in docs]


@renderer("find")
async def render_find(session: dict):
    token = session["token"]
    data = session["data"]
    if data.get("step") == "choose":
        candidates = data.get("candidates") or []
        page_size = 8
        pages = max(1, (len(candidates) + page_size - 1) // page_size)
        page = min(max(0, int(data.get("page") or 0)), pages - 1)
        data["page"] = page
        chunk = candidates[page * page_size : (page + 1) * page_size]
        rows = [
            [btn(token, f"{item['name']} · {item['collection_name']}"[:32], "pick", index + page * page_size)]
            for index, item in enumerate(chunk)
        ]
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "prev_names"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "next_names"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "✖ Close", "cl")])
        text = (
            f"{panel_title('CHOOSE CHARACTER', '🔎')}\n"
            f"I found <b>{len(candidates)}</b> similar character names for <b>{esc(data['query'])}</b>.\n"
            "Choose the character you meant; card variants will be shown next.\n\n"
            f"<i>Page {page + 1}/{pages}</i>"
        )
        return clip(text, 3500), markup(rows)

    candidate = data.get("selected") or {}
    cards = await _cards_for_candidate(candidate)
    page_size = 12
    pages = max(1, (len(cards) + page_size - 1) // page_size)
    page = min(max(0, int(data.get("cards_page") or 0)), pages - 1)
    data["cards_page"] = page
    chunk = cards[page * page_size : (page + 1) * page_size]
    lines = [
        f"{panel_title('CHARACTER CARDS', '🔎')}",
        f"├─ 🎴 <b>{esc(candidate.get('name') or 'Unknown')}</b>",
        f"├─ 🎌 {esc(candidate.get('collection_name') or 'Unknown')}",
        f"├─ Card variants: <b>{len(cards)}</b>",
        "",
    ]
    for card in chunk:
        rarity = f"{badge(card.get('rarity'))} {esc((card.get('rarity') or {}).get('name') or 'Unknown')}"
        event = f" · {badge(card.get('event'))} {esc((card.get('event') or {}).get('name') or '')}" if card.get("event") else ""
        lines.append(f"{int(card['character_id'])} | {rarity} | {esc(card['name'])}{event}")
    if not cards:
        lines.append("╰─ No card variants are currently archived.")

    # One name-based inline handoff for the selected character, never one button per card ID.
    rows = [[InlineKeyboardButton(
        text="🔎 Search this name in Inline",
        switch_inline_query_current_chat=str(candidate["name"]),
    )]] if cards else []
    nav = []
    if page > 0:
        nav.append(btn(token, "‹ Prev cards", "prev_cards"))
    if page < pages - 1:
        nav.append(btn(token, "Next cards ›", "next_cards"))
    if nav:
        rows.append(nav)
    if len(data.get("candidates") or []) > 1:
        rows.append([btn(token, "‹ Back to matches", "back")])
    rows.append([btn(token, "✖ Close", "cl")])
    lines.append(f"\n<i>Page {page + 1}/{pages}</i>")
    return clip("\n".join(lines), 3900), markup(rows)


@action("find", "pick")
async def pick_candidate(callback, session, arg, state) -> None:
    try:
        index = int(arg)
        candidate = session["data"]["candidates"][index]
    except (TypeError, ValueError, IndexError, KeyError):
        await callback.answer("That match is no longer available.", show_alert=True)
        return
    session["data"]["selected"] = candidate
    session["data"]["step"] = "cards"
    session["data"]["cards_page"] = 0
    await redraw(callback, session)


@action("find", "back")
async def back_to_matches(callback, session, arg, state) -> None:
    session["data"]["step"] = "choose"
    session["data"]["page"] = 0
    session["data"].pop("selected", None)
    await redraw(callback, session)


@action("find", "prev_names")
async def prev_name_page(callback, session, arg, state) -> None:
    session["data"]["page"] = max(0, int(session["data"].get("page") or 0) - 1)
    await redraw(callback, session)


@action("find", "next_names")
async def next_name_page(callback, session, arg, state) -> None:
    session["data"]["page"] = int(session["data"].get("page") or 0) + 1
    await redraw(callback, session)


@action("find", "prev_cards")
async def prev_cards_page(callback, session, arg, state) -> None:
    session["data"]["cards_page"] = max(0, int(session["data"].get("cards_page") or 0) - 1)
    await redraw(callback, session)


@action("find", "next_cards")
async def next_cards_page(callback, session, arg, state) -> None:
    session["data"]["cards_page"] = int(session["data"].get("cards_page") or 0) + 1
    await redraw(callback, session)


@router.message(Command("find"))
async def find_cmd(message: Message, command: CommandObject) -> None:
    query = (command.args or "").strip()
    if not query:
        await message.reply("Use /find Character name. A full, partial, or approximate name is enough.")
        return

    from modules.upload.handlers import _find_candidates

    matches = await _find_candidates(query, strict_fuzzy=True)
    if not matches:
        owner = await _find_owner_link(message.bot)
        await message.reply(
            f"{panel_title('CHARACTER NOT FOUND', '🔎')}\n"
            f"╰─ I couldn't identify <b>{esc(query)}</b>. Ask {owner} to add the character and its collection."
        )
        return

    # _find_candidates already groups duplicate card variants into one canonical
    # name + collection candidate, so each picker option is a character, not a card.
    distinct = []
    seen = set()
    for item in matches:
        key = (item["name_lower"], int(item["collection_id"]))
        if key in seen:
            continue
        seen.add(key)
        distinct.append({
            "name": item["name"],
            "name_lower": item["name_lower"],
            "collection_id": int(item["collection_id"]),
            "collection_name": item["collection_name"],
            "score": float(item.get("score") or 0),
        })

    session = create(
        actor_id=message.from_user.id,
        kind="find",
        data={
            "query": query,
            "candidates": distinct,
            "step": "choose" if len(distinct) > 1 else "cards",
            "page": 0,
            "cards_page": 0,
            "selected": distinct[0] if len(distinct) == 1 else None,
        },
    )
    text, keyboard = await render_find(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


_ = catalog
