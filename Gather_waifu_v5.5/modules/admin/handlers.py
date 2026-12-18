"""فقط مالک ادمین اضافه یا کم می‌کند. دسترسی‌ها تیکی هستند."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from core import memory
from core.db import db
from core.formatting import display_name, esc, panel_title, user_link
from core.panels import action, bind, btn, create, drop, markup, redraw, renderer
from core.perms import PERMISSIONS, blank_perms, is_owner, owner_gate
from core.rules import paginate
from core.targets import describe, target_from
from core.timeutils import fmt_stamp, utcnow

router = Router(name="admin")

_AUDIT_ACTIONS = (
    ("fdrop", "fdrop"),
    ("fullcheck", "Fullcheck"),
    ("give", "give"),
    ("remove", "remove"),
    ("gban", "gban"),
    ("gunban", "gunban"),
    ("broadcast", "broadcast"),
    ("changerative", "rative"),
    ("upload", "upload"),
    ("update", "update"),
    ("artist", "artist"),
    ("tharem", "tharem"),
    ("wipe", "harem wipe"),
    ("collection", "collection"),
    ("event", "event"),
    ("rarity", "rarity"),
)


def _perm_rows(token: str, perms: dict):
    rows = []
    pair = []
    for key, label in PERMISSIONS:
        mark = "✅" if perms.get(key) else "✖️"
        pair.append(btn(token, f"{mark} {label}", "tg", key))
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows.append([btn(token, "✅ Save", "save"), btn(token, "✖ Cancel", "no")])
    return rows


def _profile(data: dict) -> str:
    username = f"@{data['username']}" if data.get("username") else "no username"
    return (
        panel_title("ADMIN ACCESS", "🛡️") + "\n"
        f"├─ 👤 {user_link(data['target_id'], data.get('target_name'))}\n"
        f"├─ 🆔 <code>{data['target_id']}</code>  ·  {esc(username)}\n\n"
        "╰─ Tick permissions, then save. Nothing is written before confirmation."
    )


@renderer("adminperm")
async def render_perms(session: dict):
    return _profile(session["data"]), markup(_perm_rows(session["token"], session["data"]["perms"]))


@renderer("adminlist")
async def render_list(session: dict):
    docs = sorted(memory.admins.values(), key=lambda doc: display_name(doc).lower())
    chunk, page, pages = paginate(docs, int(session["data"].get("page") or 0), 8)
    session["data"]["page"] = page
    lines = [panel_title("ADMIN ROSTER", "🛡️"), f"├─ {len(docs)} administrators", ""]
    rows = []
    if not docs:
        lines.append("<i>No admins yet. /addadmin still works for the owner.</i>")
    for doc in chunk:
        lines.append(f"├─ 👤 {esc(display_name(doc))}  ·  <code>{doc['user_id']}</code>")
        rows.append(
            [
                btn(session["token"], f"{display_name(doc)}"[:28], "op", doc["user_id"]),
                btn(session["token"], "Audit", "au", doc["user_id"]),
            ]
        )
    nav = []
    if page > 0:
        nav.append(btn(session["token"], "‹ Prev", "pv"))
    if page < pages - 1:
        nav.append(btn(session["token"], "Next ›", "nx"))
    if nav:
        rows.append(nav)
    rows.append([btn(session["token"], "✖ Close", "cl")])
    return "\n".join(lines), markup(rows)


@renderer("adminaudit")
async def render_audit(session: dict):
    data = session["data"]
    view = data.get("view") or "home"
    token = session["token"]
    if view == "home":
        lines = [
            panel_title("ADMIN AUDIT", "🧾"),
            f"├─ {user_link(data['admin_id'], data.get('name'))}",
            "",
            "Pick a trail.",
        ]
        rows = []
        pair = []
        for key, label in _AUDIT_ACTIONS:
            pair.append(btn(token, label, "act", key))
            if len(pair) == 2:
                rows.append(pair)
                pair = []
        if pair:
            rows.append(pair)
        rows.append([btn(token, "✖ Close", "cl")])
        return "\n".join(lines), markup(rows)
    page = int(data.get("page") or 0)
    cursor = (
        db.admin_logs.find({"admin_id": int(data["admin_id"]), "action": data.get("action")})
        .sort("at", -1)
        .skip(page * 6)
        .limit(6)
    )
    logs = await cursor.to_list(6)
    total = await db.admin_logs.count_documents({"admin_id": int(data["admin_id"]), "action": data.get("action")})
    pages = max(1, (total + 5) // 6)
    lines = [panel_title(data.get("action") or "AUDIT LOG", "🧾"), f"├─ {total} entries", ""]
    if not logs:
        lines.append("<i>No entries.</i>")
    for entry in logs:
        lines.append(f"🕒 {fmt_stamp(entry.get('at'))}\n{entry.get('summary') or '—'}\n")
    rows = []
    nav = []
    if page > 0:
        nav.append(btn(token, "‹ Prev", "pv"))
    if page < pages - 1:
        nav.append(btn(token, "Next ›", "nx"))
    if nav:
        rows.append(nav)
    rows.append([btn(token, "‹ Back", "home"), btn(token, "✖ Close", "cl")])
    return "\n".join(lines).strip(), markup(rows)


async def _open_perms(message: Message, target_id: int, name: str, username: str | None) -> None:
    if is_owner(target_id):
        await message.reply("The owner already has every permission, and isn't stored as an admin.")
        return
    existing = memory.admins.get(target_id)
    perms = {**blank_perms(), **(existing.get("perms") or {})} if existing else blank_perms()
    session = create(
        actor_id=message.from_user.id,
        kind="adminperm",
        data={
            "target_id": target_id,
            "target_name": name,
            "username": username,
            "perms": perms,
            "existed": bool(existing),
        },
    )
    text, keyboard = await render_perms(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@router.message(Command("addadmin"))
@router.message(Command("addadmim"))
async def add_admin(message: Message, command: CommandObject) -> None:
    if not await owner_gate(message):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to someone, or send /addadmin user-id.")
        return
    target_id, name, username, _rest = found
    await _open_perms(message, target_id, name, username)


@action("adminperm", "tg")
async def toggle_perm(callback, session, arg, state) -> None:
    if arg not in session["data"]["perms"]:
        await callback.answer()
        return
    session["data"]["perms"][arg] = not session["data"]["perms"][arg]
    await redraw(callback, session)


@action("adminperm", "no")
async def cancel_perm(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Admin change cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("adminperm", "save")
async def save_perm(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    data = session["data"]
    doc = {
        "user_id": int(data["target_id"]),
        "first_name": data.get("target_name") or str(data["target_id"]),
        "display_name": data.get("target_name") or str(data["target_id"]),
        "username": data.get("username"),
        "perms": data["perms"],
        "added_by": callback.from_user.id,
        "added_at": utcnow(),
    }
    await db.admins.update_one({"user_id": doc["user_id"]}, {"$set": doc}, upsert=True)
    memory.remember_admin(doc)
    drop(session["token"])
    on = [label for key, label in PERMISSIONS if doc["perms"].get(key)]
    text = (
        "✅ <b>Admin saved.</b>\n"
        f"{user_link(doc['user_id'], doc.get('display_name') or doc['first_name'])}\n"
        + (", ".join(on) if on else "<i>No permissions ticked. They can be edited later.</i>")
    )
    try:
        await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer("Saved")


@router.message(Command("removeadmin"))
async def remove_admin(message: Message, command: CommandObject) -> None:
    if not await owner_gate(message):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to an admin, or send /removeadmin user-id.")
        return
    target_id, name, username, _rest = found
    if is_owner(target_id):
        await message.reply("The owner can't be removed.")
        return
    if target_id not in memory.admins:
        await message.reply("That person isn't an admin.")
        return
    session = create(
        actor_id=message.from_user.id,
        kind="adminrm",
        data={"target_id": target_id, "target_name": name, "username": username},
    )
    text = f"Remove admin {user_link(target_id, name)} <code>{target_id}</code>?"
    keyboard = markup([[btn(session["token"], "✅ Remove", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@renderer("adminrm")
async def render_rm(session: dict):
    data = session["data"]
    text = f"Remove admin {user_link(data['target_id'], data.get('target_name'))}?"
    keyboard = markup([[btn(session["token"], "✅ Remove", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    return text, keyboard


@action("adminrm", "no")
async def cancel_rm(callback, session, arg, state) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ Removal cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("adminrm", "yes")
async def do_rm(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    target = int(session["data"]["target_id"])
    await db.admins.delete_one({"user_id": target})
    memory.forget_admin(target)
    drop(session["token"])
    try:
        await callback.message.edit_text(
            f"✅ {user_link(target, session['data'].get('target_name'))} is no longer an admin.",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Removed")


@router.message(Command("adminlist"))
async def admin_list(message: Message) -> None:
    if not await owner_gate(message):
        return
    session = create(actor_id=message.from_user.id, kind="adminlist", data={"page": 0})
    text, keyboard = await render_list(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("adminlist", "op")
async def open_from_list(callback, session, arg, state) -> None:
    target = int(arg)
    doc = memory.admins.get(target)
    if not doc:
        await callback.answer("That admin is gone.", show_alert=True)
        return
    fresh = create(
        actor_id=callback.from_user.id,
        kind="adminperm",
        data={
            "target_id": target,
            "target_name": display_name(doc),
            "username": doc.get("username"),
            "perms": {**blank_perms(), **(doc.get("perms") or {})},
            "existed": True,
        },
    )
    text, keyboard = await render_perms(fresh)
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
        bind(fresh, callback.message, media=False)
    except Exception:
        pass
    drop(session["token"])
    await callback.answer()


@action("adminlist", "au")
async def audit_from_list(callback, session, arg, state) -> None:
    await _open_audit(callback, int(arg), replace_token=session["token"])


@router.message(Command("admininfo"))
async def admin_info(message: Message, command: CommandObject) -> None:
    if not await owner_gate(message):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply("Reply to an admin, or send /admininfo user-id.")
        return
    target_id, name, _username, _rest = found
    if target_id not in memory.admins and not is_owner(target_id):
        await message.reply("That person isn't an admin.")
        return
    session = create(
        actor_id=message.from_user.id,
        kind="adminaudit",
        data={"admin_id": target_id, "name": name, "view": "home", "page": 0},
    )
    text, keyboard = await render_audit(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


async def _open_audit(callback, admin_id: int, replace_token: str | None = None) -> None:
    doc = memory.admins.get(admin_id)
    name = display_name(doc) if doc else (await describe(callback.bot, admin_id))[0]
    session = create(
        actor_id=callback.from_user.id,
        kind="adminaudit",
        data={"admin_id": admin_id, "name": name, "view": "home", "page": 0},
    )
    text, keyboard = await render_audit(session)
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
        bind(session, callback.message, media=False)
    except Exception:
        pass
    if replace_token:
        drop(replace_token)
    await callback.answer()


@action("adminaudit", "act")
async def open_action(callback, session, arg, state) -> None:
    session["data"]["view"] = "logs"
    session["data"]["action"] = arg
    session["data"]["page"] = 0
    await redraw(callback, session)


@action("adminaudit", "home")
async def audit_home(callback, session, arg, state) -> None:
    session["data"]["view"] = "home"
    session["data"]["page"] = 0
    await redraw(callback, session)
