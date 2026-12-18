"""پنل کاربر برای ادمین. حذف هارم فقط مال مالک است."""

from __future__ import annotations

import html
from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core.audit import audit
from core.db import db
from core.formatting import clip, display_name, esc, panel_title, profile_text, user_link
from core.panels import action, bind, btn, create, markup, redraw, renderer
from core.perms import gate, has_perm, is_owner, is_privileged
from core.targets import target_from
from core.timeutils import fmt_stamp
from core.transfer import wipe_harem
from core.users import apply_ban, ensure_user_id, fetch_characters, rank_for, refresh_user_stats
from modules.mystats.handlers import _rows

router = Router(name="upanel")


async def _profile_block(user: dict) -> str:
    chars = await fetch_characters(list(user.get("harem") or []))
    rank = await rank_for(int(user.get("value_mid") or 0), int(user.get("card_count") or 0))
    base = profile_text(user, _rows(user, chars), rank)
    username = f"@{user['username']}" if user.get("username") else "no username"
    ban = user.get("ban") or {}
    reason = ban.get("reason") if ban else None
    extra = [
        "",
        panel_title("ADMIN VIEW", "🛡️"),
        f"├─ 🔗 <b>Username:</b> {esc(username)}",
        f"├─ 🎯 <b>Today:</b> {int(user.get('daily_gathers') or 0)} gathers",
        f"├─ 🎨 <b>Successful art requests:</b> {int(user.get('successful_art_requests') or 0)}",
        f"├─ 🆔 <b>Player ID:</b> {int(user['user_id'])}",
        f"╰─ 🚀 <b>Started bot:</b> {'yes' if user.get('started') else 'no'}",
    ]
    if reason:
        extra.append(f"Ban reason  {esc(reason)}")
    return clip("\n".join([base, *extra]), 3900)


async def _known_groups(user_id: int, bot) -> list[dict]:
    """Return groups where this player has a recorded successful gather."""
    key = f"gatherers.{int(user_id)}"
    totals: dict[int, int] = {}
    latest: dict[int, str] = {}
    titles: dict[int, str] = {}
    usernames: dict[int, str | None] = {}
    async for row in db.group_daily.find(
        {key: {"$exists": True}},
        {"chat_id": 1, "gatherers": 1, "date": 1, "title": 1, "username": 1},
    ):
        try:
            chat_id = int(row["chat_id"])
            count = max(0, int((row.get("gatherers") or {}).get(str(user_id)) or 0))
        except (TypeError, ValueError, KeyError):
            continue
        if not count:
            continue
        totals[chat_id] = totals.get(chat_id, 0) + count
        date = str(row.get("date") or "")
        if date >= latest.get(chat_id, ""):
            latest[chat_id] = date
            titles[chat_id] = row.get("title") or str(chat_id)
            usernames[chat_id] = row.get("username")

    if not totals:
        return []
    chat_docs: dict[int, dict] = {}
    async for doc in db.chats.find(
        {"chat_id": {"$in": list(totals)}},
        {"chat_id": 1, "title": 1, "username": 1, "invite_link": 1, "active": 1},
    ):
        chat_docs[int(doc["chat_id"])] = doc

    result = []
    for chat_id, count in totals.items():
        saved = chat_docs.get(chat_id) or {}
        title = saved.get("title") or titles.get(chat_id) or str(chat_id)
        username = saved.get("username") or usernames.get(chat_id)
        link = f"https://t.me/{username}" if username else saved.get("invite_link")
        # Use the link already known to Group Management; never mint a fresh invite here.
        if not link and bot:
            try:
                chat = await bot.get_chat(chat_id)
                current_link = getattr(chat, "invite_link", None)
                if current_link:
                    link = current_link
                    await db.chats.update_one(
                        {"chat_id": chat_id},
                        {"$set": {"invite_link": current_link}},
                        upsert=True,
                    )
            except Exception:
                pass
        result.append({
            "chat_id": chat_id,
            "title": title,
            "link": link,
            "gathers": count,
            "last_seen": latest.get(chat_id),
            "active": bool(saved.get("active", True)),
        })
    result.sort(key=lambda row: (str(row["title"]).casefold(), row["chat_id"]))
    return result


@renderer("upanel")
async def render_panel(session: dict):
    token = session["token"]
    data = session["data"]
    view = data.get("view") or "main"
    user = await db.users.find_one({"user_id": int(data["target_id"])})
    if not user:
        return "That player has no record.", markup([[btn(token, "✖ Close", "cl")]])
    if view == "groups":
        groups = await _known_groups(int(data["target_id"]), data.get("_bot"))
        page_size = 8
        pages = max(1, (len(groups) + page_size - 1) // page_size)
        page = min(max(0, int(data.get("groups_page") or 0)), pages - 1)
        data["groups_page"] = page
        chunk = groups[page * page_size : (page + 1) * page_size]
        lines = [panel_title("KNOWN GROUPS", "🌐"), f"├─ Groups: <b>{len(groups)}</b>", ""]
        if not groups:
            lines.append("╰─ <i>This player has no recorded successful gathers in tracked groups.</i>")
        else:
            for row in chunk:
                title = esc(row["title"])
                if row.get("link"):
                    title = f'<a href="{html.escape(str(row["link"]), quote=True)}">{title}</a>'
                state_label = "active" if row.get("active") else "inactive"
                lines.extend([
                    f"╭─ {title}",
                    f"├─ 🆔 Group ID: <code>{row['chat_id']}</code>",
                    f"├─ 🎯 Successful gathers: <b>{row['gathers']:,}</b>",
                    f"╰─ Last recorded: {esc(row.get('last_seen') or '—')} · {state_label}",
                    "",
                ])
            lines.append(f"<i>Page {page + 1}/{pages}</i>")
        rows = []
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "groupsprev"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "groupsnext"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "main"), btn(token, "✖ Close", "cl")])
        return clip("\n".join(lines), 3900), markup(rows)
    if view == "speeds":
        speeds = list(user.get("gather_speeds") or [])
        lines = [
            panel_title("GATHER SPEED", "⚡️"),
            user_link(user["user_id"], display_name(user)),
            "",
        ]
        if not speeds:
            lines.append("<i>No timed gathers yet.</i>")
        else:
            values = [float(item.get("speed") or 0) for item in speeds]
            fastest = min(values)
            average = sum(values) / len(values)
            lines.append(f"Fastest  <b>{fastest:.1f}S</b>  ·  average <b>{average:.1f}S</b>")
            lines.append("")
            ordered = list(reversed(speeds))
            for index, item in enumerate(ordered, start=1):
                title = item.get("chat_title") or item.get("chat_id") or "—"
                if item.get("chat_username"):
                    where = f'<a href="https://t.me/{item["chat_username"]}">{esc(title)}</a>'
                else:
                    where = f"{esc(title)} <code>{item.get('chat_id') or ''}</code>"
                lines.append(
                    f"{index}. {fmt_stamp(item.get('at'))}  ·  <b>{float(item.get('speed') or 0):.1f}S</b>"
                    f"  ·  {where}  ·  <code>{item.get('character_id')}</code>"
                )
        rows = [[btn(token, "‹ Back", "main"), btn(token, "✖ Close", "cl")]]
        return clip("\n".join(lines), 3900), markup(rows)
    if view == "ban":
        text = (
            f"⛔ Permanently ban {user_link(user['user_id'], display_name(user))}?\n"
            "They keep /harem, but can't gather, gift, or trade."
        )
        rows = [[btn(token, "✅ Ban", "doban"), btn(token, "‹ Back", "main")]]
        return text, markup(rows)
    if view == "wipe":
        text = (
            f"🗑 Delete the whole harem of {user_link(user['user_id'], display_name(user))}?\n"
            f"<b>{int(user.get('card_count') or 0)}</b> cards will be stripped and totals reduced.\n"
            "Owner only."
        )
        rows = [[btn(token, "✅ Delete harem", "dowipe"), btn(token, "‹ Back", "main")]]
        return text, markup(rows)
    text = await _profile_block(user)
    rows = [
        [btn(token, "⚡️ Gather speed", "speeds")],
        [btn(token, "🌐 Known Groups", "groups")],
    ]
    if not is_privileged(user["user_id"]):
        rows.append([btn(token, "⛔ Permanent ban", "ban")])
    if is_owner(session["actor_id"]):
        rows.append([btn(token, "🗑 Delete harem", "wipe")])
    rows.append([btn(token, "✖ Close", "cl")])
    return text, markup(rows)


async def _open(message: Message, target_id: int, name: str, username: str | None) -> None:
    await ensure_user_id(target_id, name, username)
    await refresh_user_stats(target_id)
    session = create(
        actor_id=message.from_user.id,
        kind="upanel",
        data={"target_id": target_id, "view": "main", "_bot": message.bot, "groups_page": 0},
    )
    text, keyboard = await render_panel(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@router.message(Command("upanel"))
@router.message(Command("userpanel"))
async def upanel_cmd(message: Message, command: CommandObject) -> None:
    if not await gate(message, "upanel"):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to a player, or send /upanel user-id.")
        return
    target_id, name, username, _rest = found
    await _open(message, target_id, name, username)


@action("upanel", "main")
async def to_main(callback, session, arg, state) -> None:
    session["data"]["view"] = "main"
    await redraw(callback, session)


@action("upanel", "speeds")
async def to_speeds(callback, session, arg, state) -> None:
    session["data"]["view"] = "speeds"
    await redraw(callback, session)


@action("upanel", "groups")
async def to_groups(callback, session, arg, state) -> None:
    session["data"]["view"] = "groups"
    session["data"]["groups_page"] = 0
    session["data"]["_bot"] = callback.bot
    await redraw(callback, session)


@action("upanel", "groupsprev")
async def groups_prev(callback, session, arg, state) -> None:
    session["data"]["groups_page"] = max(0, int(session["data"].get("groups_page") or 0) - 1)
    session["data"]["_bot"] = callback.bot
    await redraw(callback, session)


@action("upanel", "groupsnext")
async def groups_next(callback, session, arg, state) -> None:
    session["data"]["groups_page"] = int(session["data"].get("groups_page") or 0) + 1
    session["data"]["_bot"] = callback.bot
    await redraw(callback, session)


@action("upanel", "ban")
async def to_ban(callback, session, arg, state) -> None:
    if is_privileged(int(session["data"]["target_id"])):
        await callback.answer("Admins can't be banned.", show_alert=True)
        return
    session["data"]["view"] = "ban"
    await redraw(callback, session)


@action("upanel", "wipe")
async def to_wipe(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    session["data"]["view"] = "wipe"
    await redraw(callback, session)


@action("upanel", "doban")
async def do_ban(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "upanel"):
        await callback.answer("Access denied.", show_alert=True)
        return
    target = int(session["data"]["target_id"])
    if is_privileged(target):
        await callback.answer("Admins can't be banned.", show_alert=True)
        return
    await apply_ban(
        target,
        permanent=True,
        until=None,
        reason="Permanent ban from the user panel",
        by=callback.from_user.id,
        source="upanel",
        force=True,
    )
    await audit(callback.from_user.id, "gban", f"permanent via upanel {target}", target_id=target, permanent=True)
    session["data"]["view"] = "main"
    await redraw(callback, session, "Banned")


@action("upanel", "dowipe")
async def do_wipe(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    target = int(session["data"]["target_id"])
    await callback.answer("Deleting harem…")
    copies, unique = await wipe_harem(target)
    await audit(
        callback.from_user.id,
        "wipe",
        f"wiped harem {target} · {copies} cards",
        target_id=target,
        copies=copies,
        unique=unique,
    )
    session["data"]["view"] = "main"
    text, keyboard = await render_panel(session)
    notice = (
        f"🗑 <b>Harem deleted.</b>  {copies:,} cards removed"
        f" · {unique:,} unique.\n\n{text}"
    )
    try:
        await callback.message.edit_text(clip(notice, 3900), reply_markup=keyboard)
    except Exception:
        pass
