from __future__ import annotations

import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.db import db
from core.formatting import panel_title, user_link
from core.timeutils import today_utc
from core import memory
from core.users import sync_user_identity

router = Router(name="leaderboard")

_MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


async def _refresh_leaders(message: Message, rows: list[dict]) -> None:
    now = time.monotonic()
    for user in rows:
        user_id = int(user["user_id"])
        if now - memory.identity_sync.get(user_id, 0.0) < 45:
            continue
        try:
            telegram_user = await message.bot.get_chat(user_id)
            await sync_user_identity(telegram_user)
            user["first_name"] = telegram_user.first_name
            user["last_name"] = telegram_user.last_name
            user["display_name"] = " ".join(
                part for part in (telegram_user.first_name or "", telegram_user.last_name or "") if part
            )
        except Exception:
            # The Bot API may not expose every historical player profile.
            memory.identity_sync[user_id] = now


def _line(index: int, user: dict, primary: str, secondary: str) -> str:
    medal = _MEDALS.get(index, f"{index}.")
    return (
        f"{medal} {user_link(user['user_id'], user.get('display_name') or ' '.join(part for part in (user.get('first_name') or '', user.get('last_name') or '') if part) or None)}"
        f"  ·  <code>{user['user_id']}</code>\n"
        f"    {primary}   ·   {secondary}"
    )


@router.message(Command("leaderboard"))
async def leaderboard(message: Message) -> None:
    cursor = db.users.find({"card_count": {"$gt": 0}}).sort("card_count", -1).limit(10)
    rows = await cursor.to_list(10)
    if not rows:
        await message.reply("🏆 The leaderboard is still empty.")
        return
    await _refresh_leaders(message, rows)
    lines = [panel_title("GLOBAL LEADERBOARD", "🏆"), "├─ <i>Ranked by total cards, duplicates included.</i>", ""]
    for index, user in enumerate(rows, start=1):
        lines.append(
            _line(
                index,
                user,
                f"<b>{int(user.get('card_count') or 0):,}</b> cards",
                f"{int(user.get('unique_count') or 0):,} unique",
            )
        )
    await message.reply("\n".join(lines))


@router.message(Command("todayleaderboard"))
async def today(message: Message) -> None:
    cursor = (
        db.users.find({"last_reset_date": today_utc(), "today_gathers": {"$gt": 0}})
        .sort("today_gathers", -1)
        .limit(10)
    )
    rows = await cursor.to_list(10)
    if not rows:
        await message.reply("🌅 No gathers have landed today yet. The day resets at 00:00 UTC.")
        return
    await _refresh_leaders(message, rows)
    lines = [panel_title("TODAY'S GATHER LEADERS", "🌅"), ""]
    for index, user in enumerate(rows, start=1):
        lines.append(_line(index, user, f"<b>{int(user.get('today_gathers') or 0)}</b> gathers", "since 00:00 UTC"))
    await message.reply("\n".join(lines))
