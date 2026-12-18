"""قفل کردن گیفت و ترید تا دو کلیک همزمان یک کارت را دو بار جابه‌جا نکند."""

from __future__ import annotations

from datetime import timedelta

from pymongo import ReturnDocument

import config
from core.db import db
from core.panels import create
from core.timeutils import utcnow


async def claim_token(token: str) -> dict | None:
    now = utcnow()
    return await db.pendings.find_one_and_update(
        {"token": token, "status": "pending", "expires_at": {"$gt": now}},
        {"$set": {"status": "processing", "processing_at": now}},
        return_document=ReturnDocument.AFTER,
    )


async def close_token(token: str, status: str) -> None:
    await db.pendings.update_one({"token": token}, {"$set": {"status": status, "closed_at": utcnow()}})


async def open_offer(*, kind: str, from_id: int, to_id: int, ui: dict, has_media: bool, extra_users: list[int] | None = None) -> dict:
    seconds = config.GIFT_EXPIRE_SECONDS if kind == "gift" else config.TRADE_EXPIRE_SECONDS
    session = create(
        actor_id=from_id,
        kind=kind,
        data=dict(ui),
        extra=extra_users or [],
        ttl=seconds + 30,
        media=has_media,
    )
    expires = utcnow() + timedelta(seconds=seconds)
    await db.pendings.insert_one(
        {
            "token": session["token"],
            "kind": kind,
            "from_id": int(from_id),
            "to_id": int(to_id),
            "status": "pending",
            "has_media": has_media,
            "ui": ui,
            "expires_at": expires,
            "chat_id": None,
            "message_id": None,
        }
    )
    return session


async def bind_message(token: str, chat_id: int, message_id: int) -> None:
    await db.pendings.update_one(
        {"token": token},
        {"$set": {"chat_id": chat_id, "message_id": message_id}},
    )
