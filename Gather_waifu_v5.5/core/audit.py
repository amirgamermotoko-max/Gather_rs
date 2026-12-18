"""لاگ فعالیت ادمین در دیتابیس، و لاگ کانال برای انتقال‌ها."""

from __future__ import annotations

import logging

from core.db import db
from core.timeutils import utcnow

log = logging.getLogger("bot.audit")


async def audit(admin_id: int, action: str, summary: str, **details) -> None:
    await db.admin_logs.insert_one(
        {
            "admin_id": int(admin_id),
            "action": action,
            "summary": summary,
            "details": details,
            "at": utcnow(),
        }
    )


async def channel_log(bot, channel_id: int, text: str) -> None:
    if not channel_id:
        return
    try:
        await bot.send_message(channel_id, text, disable_web_page_preview=True)
    except Exception:
        log.exception("channel log failed for %s", channel_id)
