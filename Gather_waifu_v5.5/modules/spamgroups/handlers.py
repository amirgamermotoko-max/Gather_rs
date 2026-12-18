"""گروه‌هایی که امروز بیشترین دراپ را داشته‌اند. نظارت دستی، نه بن خودکار."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

import config
from core.db import db
from core.formatting import clip, esc, panel_title, user_link
from core.panels import action, bind, btn, create, markup, redraw, renderer
from core.perms import gate
from core.rules import paginate
from core.timeutils import today_utc

router = Router(name="spamgroups")


async def _link(bot, doc: dict) -> str | None:
    username = doc.get("username")
    if username:
        return f"https://t.me/{username}"
    try:
        chat = await bot.get_chat(int(doc["chat_id"]))
    except Exception:
        return None
    if chat.username:
        return f"https://t.me/{chat.username}"
    return getattr(chat, "invite_link", None)


async def _members(bot, chat_id: int) -> str:
    try:
        return f"{await bot.get_chat_member_count(chat_id):,}"
    except Exception:
        return "—"


@renderer("spamgroups")
async def render_spam(session: dict):
    token = session["token"]
    today = today_utc()
    cursor = db.group_daily.find({"date": today, "drops": {"$gt": 0}}).sort("drops", -1).limit(config.SPAM_GROUP_LIMIT)
    groups = await cursor.to_list(config.SPAM_GROUP_LIMIT)
    chunk, page, pages = paginate(groups, int(session["data"].get("page") or 0), 4)
    session["data"]["page"] = page
    lines = [
        panel_title("ACTIVE GROUPS TODAY", "🚨"),
        f"├─ {today} UTC · top {len(groups)}",
        "",
    ]
    if not groups:
        lines.append("<i>No drops have landed today.</i>")
    gatherer_ids: list[int] = []
    for doc in chunk:
        for key in (doc.get("gatherers") or {}):
            if str(key).isdigit():
                gatherer_ids.append(int(key))
    names: dict[int, str] = {}
    if gatherer_ids:
        async for user in db.users.find({"user_id": {"$in": gatherer_ids}}, {"user_id": 1, "first_name": 1, "last_name": 1, "display_name": 1}):
            names[int(user["user_id"])] = user.get("display_name") or " ".join(part for part in (user.get("first_name") or "", user.get("last_name") or "") if part) or str(user["user_id"])
    bot = session["data"].get("_bot")
    start_index = page * 4
    for offset, doc in enumerate(chunk, start=start_index + 1):
        title = doc.get("title") or doc["chat_id"]
        link = await _link(bot, doc) if bot else None
        title_html = f'<a href="{link}">{esc(title)}</a>' if link else esc(title)
        members = await _members(bot, int(doc["chat_id"])) if bot else "—"
        lines.append(
            f"╭─「 <b>{offset}.</b> {title_html} 」\n"
            f"├─ 💫 Drops <b>{int(doc.get('drops') or 0)}</b>  ·  🎯 Gathers <b>{int(doc.get('caught') or 0)}</b>"
            f"  ·  👥 Members <b>{members}</b>\n"
            f"╰─ <code>{doc['chat_id']}</code>"
        )
        ranked = sorted((doc.get("gatherers") or {}).items(), key=lambda item: int(item[1]), reverse=True)[:8]
        if not ranked:
            lines.append("<i>No successful gathers.</i>")
        for user_id, count in ranked:
            if not str(user_id).isdigit():
                continue
            uid = int(user_id)
            lines.append(f"  ├─ {user_link(uid, names.get(uid))}  <b>×{int(count)}</b>")
        lines.append("")
    lines.append(f"<i>Page {page + 1}/{pages}</i>")
    rows = []
    nav = []
    if page > 0:
        nav.append(btn(token, "‹ Prev", "pv"))
    if page < pages - 1:
        nav.append(btn(token, "Next ›", "nx"))
    if nav:
        rows.append(nav)
    rows.append([btn(token, "↻ Refresh", "rf"), btn(token, "✖ Close", "cl")])
    return clip("\n".join(lines), 3900), markup(rows)


@router.message(Command("spamgroups"))
async def spam_cmd(message: Message) -> None:
    if not await gate(message, "spamgroups"):
        return
    session = create(actor_id=message.from_user.id, kind="spamgroups", data={"page": 0, "page_key": "page"})
    session["data"]["_bot"] = message.bot
    text, keyboard = await render_spam(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("spamgroups", "rf")
async def refresh(callback, session, arg, state) -> None:
    session["data"]["_bot"] = callback.bot
    await redraw(callback, session, "Refreshed")
