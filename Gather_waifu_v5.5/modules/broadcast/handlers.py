"""برادکست با پیش‌نمایش. سرعت ارسال محدود است تا به فلود تلگرام نخورد."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Router
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command
from aiogram.types import Message

from core.audit import audit
from core.db import db
from core.panels import action, bind, btn, create, drop, markup, redraw, renderer
from core.perms import gate
from core import memory

router = Router(name="broadcast")
log = logging.getLogger("bot.broadcast")


def _label(mode: str) -> str:
    return {"pv": "Private chats", "groups": "Groups", "both": "Private + groups"}.get(mode, mode)


@renderer("broadcast")
async def render_broadcast(session: dict):
    data = session["data"]
    token = session["token"]
    if data.get("view") == "target":
        text = "✦ <b>Who receives it</b> ✦\nPick a target, then you'll come back."
        keyboard = markup(
            [
                [btn(token, "✉ Private chats", "set", "pv")],
                [btn(token, "👥 Groups", "set", "groups")],
                [btn(token, "✦ Both", "set", "both")],
                [btn(token, "‹ Back", "back")],
            ]
        )
        return text, keyboard
    text = (
        "📣 <b>Broadcast</b>\n\n"
        f"Target  <b>{_label(data.get('mode') or 'both')}</b>\n"
        "Preview sends a copy here. Send starts the run."
    )
    keyboard = markup(
        [
            [btn(token, "🎯 Target", "target"), btn(token, "👁 Preview", "preview")],
            [btn(token, "✅ Send", "send"), btn(token, "✖ Cancel", "no")],
        ]
    )
    return text, keyboard


@router.message(Command("broadcast"))
async def broadcast_cmd(message: Message) -> None:
    if not await gate(message, "broadcast"):
        return
    if not message.reply_to_message:
        await message.reply("Reply to the message you want to broadcast, then send /broadcast.")
        return
    origin = message.reply_to_message
    session = create(
        actor_id=message.from_user.id,
        kind="broadcast",
        data={
            "mode": "both",
            "view": "main",
            "from_chat": origin.chat.id,
            "message_id": origin.message_id,
        },
    )
    text, keyboard = await render_broadcast(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("broadcast", "target")
async def choose_target(callback, session, arg, state) -> None:
    session["data"]["view"] = "target"
    await redraw(callback, session)


@action("broadcast", "back")
async def back(callback, session, arg, state) -> None:
    session["data"]["view"] = "main"
    await redraw(callback, session)


@action("broadcast", "set")
async def set_mode(callback, session, arg, state) -> None:
    if arg in {"pv", "groups", "both"}:
        session["data"]["mode"] = arg
    session["data"]["view"] = "main"
    await redraw(callback, session, "Target updated")


@action("broadcast", "preview")
async def preview(callback, session, arg, state) -> None:
    data = session["data"]
    await callback.message.answer("👁 Preview")
    try:
        await callback.bot.copy_message(callback.message.chat.id, data["from_chat"], data["message_id"])
    except Exception as exc:
        await callback.answer(f"Preview failed: {exc}", show_alert=True)
        return
    await callback.answer()


@action("broadcast", "no")
async def cancel(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Broadcast cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


async def _targets(mode: str) -> list[int]:
    found: list[int] = []
    if mode in {"pv", "both"}:
        async for doc in db.users.find({"started": True}, {"user_id": 1}):
            found.append(int(doc["user_id"]))
    if mode in {"groups", "both"}:
        async for doc in db.chats.find(
            {"active": True, "type": {"$in": ["group", "supergroup"]}},
            {"chat_id": 1},
        ):
            found.append(int(doc["chat_id"]))
    return found


async def _run(bot, session_chat: int, session_message: int, actor: int, mode: str, origin_chat: int, origin_message: int) -> None:
    targets = await _targets(mode)
    ok = 0
    fail = 0
    for index, chat_id in enumerate(targets, start=1):
        try:
            await bot.copy_message(chat_id, origin_chat, origin_message)
            ok += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after + 0.5)
            try:
                await bot.copy_message(chat_id, origin_chat, origin_message)
                ok += 1
            except Exception:
                fail += 1
        except Exception:
            fail += 1
        if index % 25 == 0:
            try:
                await bot.edit_message_text(
                    f"📣 Sending… {index}/{len(targets)}\nDelivered {ok} · failed {fail}",
                    chat_id=session_chat,
                    message_id=session_message,
                )
            except Exception:
                pass
        await asyncio.sleep(0.05)
    try:
        await bot.edit_message_text(
            f"✅ <b>Broadcast finished.</b>\nTarget {_label(mode)}\nDelivered {ok} · failed {fail}",
            chat_id=session_chat,
            message_id=session_message,
        )
    except Exception:
        log.exception("broadcast status edit failed")
    await audit(actor, "broadcast", f"mode {mode} · delivered {ok} · failed {fail}", mode=mode, ok=ok, fail=fail)


@action("broadcast", "send")
async def send(callback, session, arg, state) -> None:
    data = session["data"]
    drop(session["token"])
    await callback.message.edit_text("📣 Broadcast started…", reply_markup=None)
    await callback.answer()
    task = asyncio.create_task(
        _run(
            callback.bot,
            callback.message.chat.id,
            callback.message.message_id,
            callback.from_user.id,
            data.get("mode") or "both",
            data["from_chat"],
            data["message_id"],
        )
    )
    memory.track(task)
