"""پنل‌های شیشه‌ای. کلیک فقط برای کسی است که پنل را باز کرده، مگر extra برای ترید."""

from __future__ import annotations

import logging
import secrets
import time

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

log = logging.getLogger("bot.panels")

SESSIONS: dict[str, dict] = {}
HANDLERS: dict[tuple[str, str], object] = {}
RENDERERS: dict[str, object] = {}


def action(kind: str, name: str):
    def decorate(fn):
        HANDLERS[(kind, name)] = fn
        return fn

    return decorate


def renderer(kind: str):
    def decorate(fn):
        RENDERERS[kind] = fn
        return fn

    return decorate


def create(*, actor_id: int, kind: str, data: dict, extra: list[int] | None = None, ttl: int = 1800, media: bool = False) -> dict:
    token = secrets.token_hex(4)
    SESSIONS[token] = {
        "token": token,
        "actor_id": int(actor_id),
        "extra": {int(item) for item in (extra or [])},
        "kind": kind,
        "data": data,
        "expires": time.time() + ttl,
        "media": media,
        "chat_id": None,
        "message_id": None,
    }
    return SESSIONS[token]


def drop(token: str) -> None:
    SESSIONS.pop(token, None)


def gc() -> None:
    now = time.time()
    for token in [key for key, value in SESSIONS.items() if value["expires"] < now]:
        SESSIONS.pop(token, None)


def allowed(session: dict, user_id: int) -> bool:
    return int(user_id) == session["actor_id"] or int(user_id) in session["extra"]


def put(token: str, session: dict) -> None:
    SESSIONS[token] = session


def btn(token: str, text: str, act: str, arg: str | int | None = None, **kwargs) -> InlineKeyboardButton:
    data = f"s:{token}:{act}" if arg is None else f"s:{token}:{act}:{arg}"
    if len(data.encode("utf-8")) > 64:
        raise ValueError(f"callback too long: {data}")
    return InlineKeyboardButton(text=text, callback_data=data, **kwargs)


def markup(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def bind(session: dict, message, media: bool | None = None) -> None:
    session["chat_id"] = message.chat.id
    session["message_id"] = message.message_id
    if media is not None:
        session["media"] = media


async def edit_bound(bot, session: dict, text: str, keyboard) -> None:
    if not session.get("chat_id") or not session.get("message_id"):
        return
    if session.get("media"):
        await bot.edit_message_caption(
            chat_id=session["chat_id"],
            message_id=session["message_id"],
            caption=text,
            reply_markup=keyboard,
        )
    else:
        await bot.edit_message_text(
            text,
            chat_id=session["chat_id"],
            message_id=session["message_id"],
            reply_markup=keyboard,
        )


async def refresh(callback, session: dict, text: str, keyboard) -> None:
    try:
        if session.get("media"):
            await callback.message.edit_caption(caption=text, reply_markup=keyboard)
        else:
            await callback.message.edit_text(text, reply_markup=keyboard)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        raise


async def redraw(callback, session: dict, toast: str | None = None, alert: bool = False) -> None:
    renderer_fn = RENDERERS.get(session["kind"])
    if renderer_fn is None:
        await callback.answer("This panel is unavailable.", show_alert=True)
        return
    text, keyboard = await renderer_fn(session)
    if text is not None:
        try:
            await refresh(callback, session, text, keyboard)
        except TelegramBadRequest as exc:
            log.warning("panel refresh failed: %s", exc)
            await callback.answer("Couldn't refresh this panel.", show_alert=True)
            return
    if toast is None:
        await callback.answer()
    else:
        await callback.answer(toast, show_alert=alert)


async def redraw_token(bot, token: str) -> None:
    from aiogram.exceptions import TelegramBadRequest

    session = SESSIONS.get(token)
    renderer_fn = RENDERERS.get(session["kind"]) if session else None
    if not session or renderer_fn is None:
        return
    text, keyboard = await renderer_fn(session)
    if text is None:
        return
    try:
        await edit_bound(bot, session, text, keyboard)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


def nav_row(token: str, page: int, pages: int) -> list[InlineKeyboardButton]:
    row = []
    if page > 0:
        row.append(btn(token, "‹ Prev", "pv"))
    if page < pages - 1:
        row.append(btn(token, "Next ›", "nx"))
    return row
