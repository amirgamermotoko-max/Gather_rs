"""یک روتر برای همه دکمه‌های پنل. ماژول‌ها فقط action ثبت می‌کنند."""

from __future__ import annotations

import time

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from core.db import db
from core.panels import HANDLERS, SESSIONS, allowed, drop, redraw
from core.timeutils import as_utc, utcnow

router = Router(name="panels")


async def resolve(token: str) -> dict | None:
    session = SESSIONS.get(token)
    if session and session["expires"] > time.time():
        return session
    doc = await db.pendings.find_one({"token": token})
    if not doc or doc.get("status") != "pending":
        return None
    expires = as_utc(doc.get("expires_at"))
    if expires is None or expires <= utcnow():
        return None
    extra = set()
    if doc.get("kind") == "trade" and doc.get("to_id"):
        extra.add(int(doc["to_id"]))
    session = {
        "token": token,
        "actor_id": int(doc["from_id"]),
        "extra": extra,
        "kind": doc["kind"],
        "data": dict(doc.get("ui") or {}),
        "expires": expires.timestamp(),
        "media": bool(doc.get("has_media")),
        "chat_id": doc.get("chat_id"),
        "message_id": doc.get("message_id"),
    }
    SESSIONS[token] = session
    return session


@router.callback_query(F.data.startswith("s:"))
async def on_panel(callback: CallbackQuery, state: FSMContext) -> None:
    parts = (callback.data or "").split(":")
    if len(parts) < 3:
        await callback.answer()
        return
    token, act = parts[1], parts[2]
    arg = parts[3] if len(parts) > 3 else None
    session = await resolve(token)
    if session is None:
        await callback.answer("This panel expired.", show_alert=True)
        return
    if not callback.from_user or not allowed(session, callback.from_user.id):
        await callback.answer("This button isn't for you.", show_alert=True)
        return
    if act == "cl":
        if session["kind"] in {"gift", "trade"}:
            from services.pending import claim_token, close_token

            claimed = await claim_token(token)
            if claimed:
                await close_token(token, "cancelled")
        try:
            await callback.message.delete()
        except Exception:
            try:
                await callback.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass
        drop(token)
        await callback.answer("Closed")
        return
    handler = HANDLERS.get((session["kind"], act))
    if handler is None and act in {"pv", "nx"}:
        key = session["data"].get("page_key") or "page"
        current = int(session["data"].get(key) or 0)
        session["data"][key] = max(0, current + (1 if act == "nx" else -1))
        await redraw(callback, session)
        return
    if handler is None:
        await callback.answer("That action is gone.", show_alert=True)
        return
    await handler(callback, session, arg, state)
