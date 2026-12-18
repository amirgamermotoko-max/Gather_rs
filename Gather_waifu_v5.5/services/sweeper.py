"""منقضی کردن ترید و گیفت از روی تاریخ، نه شمارش معکوس جدا برای هر کدام."""

from __future__ import annotations

import logging
from datetime import timedelta

from core.db import db
from core.timeutils import utcnow

log = logging.getLogger("bot.sweeper")


async def expire_due(bot) -> None:
    now = utcnow()
    stuck_before = now - timedelta(seconds=90)
    await db.pendings.update_many(
        {
            "status": "processing",
            "processing_at": {"$lt": stuck_before},
            "expires_at": {"$gt": now},
        },
        {"$set": {"status": "pending"}},
    )
    cursor = db.pendings.find(
        {"status": {"$in": ["pending", "processing"]}, "expires_at": {"$lte": now}}
    )
    async for doc in cursor:
        result = await db.pendings.update_one(
            {"_id": doc["_id"], "status": {"$in": ["pending", "processing"]}},
            {"$set": {"status": "expired"}},
        )
        if result.modified_count:
            await _mark(bot, doc)


async def _mark(bot, doc: dict) -> None:
    kind = doc.get("kind")
    if kind == "request_art":
        # Request Art uses only a temporary moderation record. Remove it after
        # expiry, even if the bot message was deleted or never fully posted.
        if doc.get("chat_id") and doc.get("message_id"):
            try:
                await bot.edit_message_caption(
                    chat_id=doc["chat_id"],
                    message_id=doc["message_id"],
                    caption="⌛ <b>This art request expired.</b>",
                    reply_markup=None,
                )
            except Exception:
                log.info("could not mark expired art request %s", doc.get("token"))
        await db.pendings.delete_one({"_id": doc["_id"]})
        return
    if not doc.get("chat_id") or not doc.get("message_id"):
        return
    text = "⌛ <b>This gift expired.</b>" if kind == "gift" else "⌛ <b>This trade expired.</b>"
    try:
        if doc.get("has_media"):
            await bot.edit_message_caption(
                chat_id=doc["chat_id"],
                message_id=doc["message_id"],
                caption=text,
                reply_markup=None,
            )
        else:
            await bot.edit_message_text(
                text,
                chat_id=doc["chat_id"],
                message_id=doc["message_id"],
                reply_markup=None,
            )
    except Exception:
        log.info("could not mark expired %s", doc.get("token"))
