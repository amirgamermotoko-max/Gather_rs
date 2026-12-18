from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from core.audit import audit
from core.db import db
from core.formatting import esc, user_link
from core.panels import SESSIONS, action, bind, btn, create, markup, redraw, renderer
from core.perms import gate
from core.rules import is_permanent_word, paginate, parse_duration
from core.targets import target_from
from core.timeutils import fmt_remaining, fmt_stamp, utcnow
from core.users import apply_ban, clear_ban, ensure_user_id
from core.wizards import ask_text, finish, text_sink

router = Router(name="gban")


@renderer("gbhist")
async def render_history(session: dict):
    user = await db.users.find_one({"user_id": session["data"]["target_id"]}, {"ban_history": 1, "first_name": 1, "last_name": 1, "display_name": 1, "ban": 1})
    history = list((user or {}).get("ban_history") or [])
    history.reverse()
    chunk, page, pages = paginate(history, int(session["data"].get("page") or 0), 5)
    session["data"]["page"] = page
    lines = [
        "✦ <b>Ban history</b> ✦",
        user_link(session["data"]["target_id"], (user or {}).get("display_name") or " ".join(part for part in ((user or {}).get("first_name") or "", (user or {}).get("last_name") or "") if part) or session["data"].get("name")),
        "",
    ]
    if not chunk:
        lines.append("<i>No bans recorded.</i>")
    for entry in chunk:
        kind = "UNBAN" if entry.get("action") == "unban" else ("PERMANENT" if entry.get("permanent") else "TIMED")
        lines.append(
            f"• <b>{kind}</b>  {fmt_stamp(entry.get('at'))}\n"
            f"  {esc(entry.get('reason') or '—')}\n"
            f"  by <code>{entry.get('by')}</code>"
        )
    rows = []
    nav = []
    if page > 0:
        nav.append(btn(session["token"], "‹ Prev", "pv"))
    if page < pages - 1:
        nav.append(btn(session["token"], "Next ›", "nx"))
    if nav:
        rows.append(nav)
    rows.append([btn(session["token"], "✖ Close", "cl")])
    return "\n".join(lines), markup(rows)


@router.message(Command("gban"))
async def gban(message: Message, command: CommandObject, state: FSMContext) -> None:
    if not await gate(message, "gban"):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to someone, or send /gban user-id.")
        return
    target_id, name, username, _rest = found
    if target_id == message.from_user.id:
        await message.reply("You can't ban yourself.")
        return
    from core.perms import is_owner, is_privileged

    if is_owner(target_id) or is_privileged(target_id):
        await message.reply("Admins and the owner can't be banned.")
        return
    await ensure_user_id(target_id, name, username)
    session = create(
        actor_id=message.from_user.id,
        kind="gban",
        data={"target_id": target_id, "target_name": name},
    )
    await ask_text(
        state,
        message,
        session["token"],
        "gban_time",
        f"⛔ Ban length for {esc(name)}.\nSend <code>12h</code>, <code>3d</code>, <code>30m</code>, or <code>permanent</code>.",
    )


@text_sink("gban_time")
async def gban_time(message: Message, state, token: str) -> None:
    session = SESSIONS.get(token)
    if not session:
        await finish(state, message)
        await message.reply("That ban prompt expired.")
        return
    permanent = is_permanent_word(message.text or "")
    duration = parse_duration(message.text or "")
    if not permanent and not duration:
        await message.reply("I didn't understand that. Examples: <code>12h</code>, <code>2d</code>, <code>permanent</code>.")
        return
    session["data"]["permanent"] = permanent
    session["data"]["until"] = None if permanent else utcnow() + duration
    await ask_text(state, message, token, "gban_reason", "Write the reason. It is stored with the ban.")


@text_sink("gban_reason")
async def gban_reason(message: Message, state, token: str) -> None:
    session = SESSIONS.get(token)
    await finish(state, message)
    if not session:
        await message.reply("That ban prompt expired.")
        return
    reason = (message.text or "").strip()[:300]
    data = session["data"]
    await apply_ban(
        int(data["target_id"]),
        permanent=bool(data.get("permanent")),
        until=data.get("until"),
        reason=reason,
        by=message.from_user.id,
        source="gban",
        force=True,
    )
    length = "permanent" if data.get("permanent") else fmt_remaining((data["until"] - utcnow()).total_seconds())
    summary = f"banned {data['target_name']} ({data['target_id']}) for {length}: {reason}"
    await audit(message.from_user.id, "gban", summary, target_id=data["target_id"], reason=reason, permanent=bool(data.get("permanent")))
    await message.reply(f"⛔ <b>Banned.</b>\n{user_link(data['target_id'], data['target_name'])}\nLength: <b>{esc(length)}</b>\nReason: {esc(reason)}")


@router.message(Command("gunban"))
async def gunban(message: Message, command: CommandObject) -> None:
    if not await gate(message, "gunban"):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to someone, or send /gunban user-id.")
        return
    target_id, name, _username, _rest = found
    session = create(actor_id=message.from_user.id, kind="gunban", data={"target_id": target_id, "target_name": name})
    text = f"Lift the ban on {user_link(target_id, name)} <code>{target_id}</code>?"
    keyboard = markup([[btn(session["token"], "✅ Unban", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@renderer("gunban")
async def render_gunban(session: dict):
    data = session["data"]
    text = f"Lift the ban on {user_link(data['target_id'], data.get('target_name'))}?"
    keyboard = markup([[btn(session["token"], "✅ Unban", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    return text, keyboard


@action("gunban", "no")
async def gunban_no(callback, session, arg, state) -> None:
    from core.panels import drop as drop_session

    drop_session(session["token"])
    try:
        await callback.message.edit_text("✖ Unban cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("gunban", "yes")
async def gunban_yes(callback, session, arg, state) -> None:
    from core.panels import drop as drop_session

    data = session["data"]
    lifted = await clear_ban(int(data["target_id"]), callback.from_user.id, "manual unban")
    await audit(
        callback.from_user.id,
        "gunban",
        f"unbanned {data.get('target_name')} ({data['target_id']})" + ("" if lifted else " (no active ban)"),
        target_id=data["target_id"],
    )
    drop_session(session["token"])
    text = "✅ Ban lifted." if lifted else "They didn't have an active ban. History was still checked."
    try:
        await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@router.message(Command("gbanhistory"))
async def history(message: Message, command: CommandObject) -> None:
    from core.perms import has_perm, is_owner

    if not message.from_user:
        return
    allowed = is_owner(message.from_user.id) or has_perm(message.from_user.id, "gban") or has_perm(message.from_user.id, "gunban")
    if not allowed:
        admin = __import__("core.memory", fromlist=["admins"]).admins.get(message.from_user.id)
        if not admin:
            return
        await message.reply("⛔ <b>Access denied.</b>\nThis command isn't in your admin permissions.")
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to someone, or send /gbanhistory user-id.")
        return
    target_id, name, _u, _r = found
    session = create(
        actor_id=message.from_user.id,
        kind="gbhist",
        data={"target_id": target_id, "name": name, "page": 0},
    )
    text, keyboard = await render_history(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


_ = redraw
