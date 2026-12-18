"""وضعیت بات. گزارش سنگین فقط با دکمه خواسته می‌شود. ری‌استارت فقط مالک."""

from __future__ import annotations

import os
import sys
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core import memory
from core.db import data_size_bytes, db, ping_ms
from core.formatting import panel_title
from core.panels import action, bind, btn, create, drop, markup, redraw, renderer
from core.perms import gate, is_owner
from core.timeutils import fmt_remaining

router = Router(name="status")


def _bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def _uptime() -> str:
    return fmt_remaining(time.monotonic() - memory.started_monotonic)


async def _full(bot) -> str:
    import psutil

    process = psutil.Process()
    rss = process.memory_info().rss
    cpu = psutil.cpu_percent(interval=0.25)
    started = time.perf_counter()
    await bot.get_me()
    telegram_ms = (time.perf_counter() - started) * 1000
    database_ms = await ping_ms()
    size = await data_size_bytes()
    groups = await db.chats.count_documents({"active": True, "type": {"$in": ["group", "supergroup"]}})
    started_users = await db.users.count_documents({"started": True})
    players = await db.users.count_documents({})
    cards = await db.characters.count_documents({})
    pending = await db.pendings.count_documents({"status": "pending"})
    return (
        f"{panel_title('SYSTEM DIAGNOSTICS', '🖥️')}\n"
        f"├─ 🟢 Polling · <b>online</b>\n"
        f"├─ ⏱️ Uptime · <b>{_uptime()}</b>\n"
        f"├─ 🧠 CPU · <b>{cpu:.0f}%</b>  ·  RAM <b>{_bytes(rss)}</b>\n"
        f"├─ 🌐 Telegram · <b>{telegram_ms:.0f} ms</b>\n"
        f"├─ 🗄️ Database · <b>{database_ms:.0f} ms</b>  ·  {_bytes(size)}\n"
        f"├─ 👥 Groups · <b>{groups}</b>\n"
        f"├─ 👤 Players · <b>{players}</b>  ·  started <b>{started_users}</b>\n"
        f"├─ 🎴 Cards · <b>{cards}</b>\n"
        f"├─ 🔁 Open gifts/trades · <b>{pending}</b>\n"
        f"╰─ 🛡️ Admins · <b>{len(memory.admins)}</b>"
    )


@renderer("status")
async def render_status(session: dict):
    token = session["token"]
    if session["data"].get("view") == "confirm":
        text = f"{panel_title('RESTART CONFIRMATION', '↻')}\n├─ Restart the bot process?\n╰─ Polling stops and the same command starts it again."
        rows = [[btn(token, "✅ Restart", "yes"), btn(token, "✖ Cancel", "back")]]
        return text, markup(rows)
    if session["data"].get("view") == "full" and session["data"].get("report"):
        text = session["data"]["report"]
    else:
        text = (
            f"{panel_title('BOT STATUS', '🟢')}\n"
            f"├─ State · <b>Running</b>\n"
            f"╰─ ⏱️ Uptime · <b>{_uptime()}</b>\n\n"
            "Full diagnostics include CPU, memory, Telegram and database health."
        )
    rows = [[btn(token, "↻ Full report", "full")]]
    if is_owner(session["actor_id"]):
        rows.append([btn(token, "⏻ Restart", "ask")])
    rows.append([btn(token, "✖ Close", "cl")])
    return text, markup(rows)


@router.message(Command("status"))
async def status_cmd(message: Message) -> None:
    if not await gate(message, "status"):
        return
    session = create(actor_id=message.from_user.id, kind="status", data={"view": "brief"})
    text, keyboard = await render_status(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("status", "full")
async def full(callback, session, arg, state) -> None:
    await callback.answer("Measuring…")
    try:
        session["data"]["report"] = await _full(callback.bot)
    except Exception as exc:
        session["data"]["report"] = f"Couldn't finish the report.\n<code>{exc}</code>"
    session["data"]["view"] = "full"
    text, keyboard = await render_status(session)
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except Exception:
        pass


@action("status", "ask")
async def ask_restart(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "confirm"
    await redraw(callback, session)


@action("status", "back")
async def back(callback, session, arg, state) -> None:
    session["data"]["view"] = "brief"
    await redraw(callback, session)


@action("status", "yes")
async def do_restart(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    drop(session["token"])
    try:
        await callback.message.edit_text("↻ Restarting…", reply_markup=None)
    except Exception:
        pass
    await callback.answer()
    os.execv(sys.executable, [sys.executable, *sys.argv])
