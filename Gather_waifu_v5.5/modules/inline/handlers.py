"""سرچ اینلاین عمومی، و سرچ داخل هارم با آیدی عددی کاربر."""

from __future__ import annotations

import re

from aiogram import Router
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultCachedMpeg4Gif,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    InputTextMessageContent,
)

from core.catalog import catalog
from core.db import db
from core.rules import name_filter_match, norm_name
from core.users import fetch_characters
from services.cards import decorate, search_filter

router = Router(name="inline")
_USER = re.compile(r"^(\d{5,15})(?:\s+(.*))?$")


def _keyboard(character_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="◈ Holders & value", callback_data=f"inf:{character_id}")]
        ]
    )


def _caption(view: dict, copies: int | None = None, owner: dict | None = None) -> str:
    from core.formatting import character_sheet

    text = character_sheet(view, view["collection_name"], view.get("rarity"), view.get("event"))
    if owner:
        from core.formatting import display_name, user_profile_link

        owner_id = int(owner["user_id"])
        owner_label = user_profile_link(
            owner_id,
            display_name(owner),
            owner.get("username"),
        )
        text = f"♡ <b>This card belongs to {owner_label}.</b>\n\n" + text
    if copies:
        text += f"\n\n♡ Owned  ×{copies}"
    text += "\n\n<i>Tap holders to see value and the top 10.</i>"
    return text[:1000]


def _result(view: dict, result_id: str, copies: int | None = None, owner: dict | None = None):
    file_id = view.get("file_id")
    if not file_id:
        return None
    title = view["name"][:64]
    if copies:
        title = f"×{copies}  {view['name']}"[:64]
    rarity_name = (view.get("rarity") or {}).get("name") or ""
    description = f"{view['collection_name']} · {rarity_name}"[:120]
    caption = _caption(view, copies, owner)
    keyboard = _keyboard(view["character_id"])
    file_type = view.get("file_type") or "photo"
    if file_type == "video":
        return InlineQueryResultCachedVideo(
            id=result_id,
            video_file_id=file_id,
            title=title,
            description=description,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    if file_type == "animation":
        return InlineQueryResultCachedMpeg4Gif(
            id=result_id,
            mpeg4_file_id=file_id,
            title=title,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    return InlineQueryResultCachedPhoto(
        id=result_id,
        photo_file_id=file_id,
        title=title,
        description=description,
        caption=caption,
        parse_mode="HTML",
        reply_markup=keyboard,
    )


def _empty(title: str, description: str):
    return InlineQueryResultArticle(
        id="none",
        title=title,
        description=description,
        input_message_content=InputTextMessageContent(message_text=title),
    )


def _matches_term(view: dict, term: str) -> bool:
    if not term:
        return True
    if name_filter_match(view["name"], view.get("parts") or [], term):
        return True
    folded = norm_name(term)
    if folded and folded in norm_name(view["collection_name"]):
        return True
    rarity = view.get("rarity") or {}
    event = view.get("event") or {}
    for doc in (rarity, event):
        if not doc:
            continue
        if folded and folded in (doc.get("name_lower") or ""):
            return True
        emoji = (doc.get("emoji") or "").lower()
        if emoji and folded == emoji:
            return True
        if doc.get("custom_emoji_id") and term.strip() == str(doc["custom_emoji_id"]):
            return True
    return False


async def _harem_results(user_id: int, term: str, offset: int = 0) -> tuple[list, str]:
    user = await db.users.find_one(
        {"user_id": user_id},
        {"harem": 1, "user_id": 1, "first_name": 1, "last_name": 1, "display_name": 1, "username": 1},
    )
    if not user or not user.get("harem"):
        return [_empty("No harem", "This id has no cards yet.")], ""
    from collections import Counter

    counts = Counter(user["harem"])
    chars = await fetch_characters(list(counts))
    matches = []
    for character_id, copies in counts.items():
        raw = chars.get(character_id)
        if not raw:
            continue
        view = decorate(raw)
        if not _matches_term(view, term):
            continue
        built = _result(view, f"h{user_id}_{character_id}"[:64], copies, owner=user)
        if built:
            matches.append(built)

    page_size = 30  # Telegram permits up to 50 inline results per answer.
    page = matches[offset : offset + page_size]
    next_offset = str(offset + page_size) if len(matches) > offset + page_size else ""
    if not page:
        return [_empty("No match in this harem", "Try a name, collection, rarity or event.")], ""
    return page, next_offset


async def _global_results(text: str, offset: int = 0) -> tuple[list, str]:
    page_size = 30
    query = db.characters.find(search_filter(text)) if text else db.characters.find()
    query = query.sort("character_id", 1 if text else -1).skip(offset).limit(page_size + 1)
    docs = [decorate(doc) async for doc in query]
    has_more = len(docs) > page_size
    docs = docs[:page_size]
    results = []
    for view in docs:
        built = _result(view, f"c{view['character_id']}")
        if built:
            results.append(built)
    next_offset = str(offset + page_size) if has_more else ""
    if results:
        return results, next_offset
    if has_more:
        return [_empty("More cards available", "Scroll to continue loading the next page.")], next_offset
    if not text and not docs and offset == 0:
        return [_empty("Archive is empty", "No cards have been uploaded yet.")], ""
    return [_empty("No characters", "Try a name, rarity, event or emoji.")], ""


@router.inline_query()
async def inline(query: InlineQuery) -> None:
    text = (query.query or "").strip()
    try:
        offset = max(0, int(query.offset or 0))
    except (TypeError, ValueError):
        offset = 0
    if offset > 1_000_000:
        offset = 0

    # A plain numeric query first resolves as a card ID (e.g. @bot 21).
    # If there is no card with that ID, a Telegram-sized numeric query can
    # still open the corresponding player's harem as before.
    if re.fullmatch(r"\d{1,12}", text):
        character = await db.characters.find_one({"character_id": int(text)})
        if character:
            view = decorate(character)
            result = _result(view, f"id{view['character_id']}")
            results = [result] if result else [_empty("Card media unavailable", "This card has no reusable Telegram file id.")]
            await query.answer(results, cache_time=5, is_personal=True, next_offset="")
            return

    match = _USER.match(text)
    if match:
        results, next_offset = await _harem_results(
            int(match.group(1)), (match.group(2) or "").strip(), offset
        )
        await query.answer(
            results,
            cache_time=2,
            is_personal=True,
            next_offset=next_offset,
        )
        return

    results, next_offset = await _global_results(text, offset)
    await query.answer(
        results,
        cache_time=10,
        is_personal=False,
        next_offset=next_offset,
    )


_ = catalog
