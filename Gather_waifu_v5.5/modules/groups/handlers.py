"""Group membership tracking and owner/admin group management commands."""

from __future__ import annotations

import asyncio
import logging
import time
from aiogram import Bot, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import ChatMemberUpdated, Message

import config
from core import memory
from core.db import db
from core.formatting import clip, esc, user_link
from core.perms import gate
from core.timeutils import today_utc, utcnow
from core.users import sync_user_identity
from services.group_guard import (
    describe_invite_status,
    enforce_minimum_members,
    has_invite_rights,
    invite_link_required,
    minimum_members,
    notify_invite_missing,
    set_invite_link_required,
    set_minimum_members,
)

router = Router(name="groups")
log = logging.getLogger("bot.groups")


def _is_group(chat) -> bool:
    return chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}


@router.my_chat_member()
async def membership(event: ChatMemberUpdated, bot: Bot) -> None:
    if not _is_group(event.chat):
        return
    new_member = event.new_chat_member
    alive = new_member.status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR} or (
        new_member.status == ChatMemberStatus.RESTRICTED and bool(getattr(new_member, "is_member", False))
    )
    chat_id = event.chat.id
    if alive:
        memory.ratives.setdefault(chat_id, config.DEFAULT_RATIVE)
        memory.chat_titles[chat_id] = event.chat.title or ""
    else:
        memory.chat_titles.pop(chat_id, None)
    await db.chats.update_one(
        {"chat_id": chat_id},
        {
            "$set": {
                "title": event.chat.title or str(chat_id),
                "username": event.chat.username,
                "type": event.chat.type,
                "active": alive,
                "updated_at": utcnow(),
            },
            "$setOnInsert": {
                "rative": config.DEFAULT_RATIVE,
                "added_at": utcnow(),
            },
        },
        upsert=True,
    )
    if not alive:
        return

    if await enforce_minimum_members(bot, chat_id, force=True):
        return
    if invite_link_required() and not await has_invite_rights(bot, chat_id, force=True):
        await notify_invite_missing(bot, chat_id, force=True)


@router.chat_member()
async def member_count_changed(event: ChatMemberUpdated, bot: Bot) -> None:
    if _is_group(event.chat) and minimum_members() > 0:
        await enforce_minimum_members(bot, event.chat.id, force=True)


@router.message(Command("mingroupmembers"))
async def minimum_group_command(message: Message, command: CommandObject) -> None:
    if not await gate(message, "groupmanagement"):
        return
    raw = (command.args or "").strip()
    if not raw.isdigit():
        await message.reply(
            "Use /mingroupmembers 100. Send <code>0</code> to disable the minimum."
        )
        return
    minimum = int(raw)
    if minimum > 10_000_000:
        await message.reply("That member limit is too high.")
        return
    await set_minimum_members(minimum)
    blocked = 0
    checked = 0
    async for group in db.chats.find({"active": True}, {"chat_id": 1}):
        checked += 1
        if await enforce_minimum_members(message.bot, int(group["chat_id"]), force=True):
            blocked += 1
    if minimum == 0:
        await message.reply(f"✅ Minimum group size disabled. Checked {checked} tracked groups.")
    else:
        await message.reply(
            f"✅ Minimum group size set to <b>{minimum:,}</b> members.\n"
            f"Checked <b>{checked}</b> tracked groups; <b>{blocked}</b> were below the limit or could not be verified, so drops are blocked there."
        )


@router.message(Command("forceinvitelink"))
async def force_invite_command(message: Message, command: CommandObject) -> None:
    if not await gate(message, "groupmanagement"):
        return
    raw = (command.args or "").strip().lower()
    if raw not in {"", "on", "off", "enable", "disable"}:
        await message.reply("Use /forceinvitelink to enable or /forceinvitelink off to disable.")
        return
    enabled = raw not in {"off", "disable"}
    await set_invite_link_required(enabled)
    if not enabled:
        await message.reply("✅ Invite-link administrator requirement disabled.")
        return

    checked = 0
    missing = 0
    async for group in db.chats.find({"active": True}, {"chat_id": 1}):
        chat_id = int(group["chat_id"])
        checked += 1
        if not await has_invite_rights(message.bot, chat_id, force=True):
            missing += 1
            await notify_invite_missing(message.bot, chat_id, force=True)
    await message.reply(
        "✅ <b>Invite-link requirement enabled.</b>\n"
        f"Checked <b>{checked}</b> tracked groups; <b>{missing}</b> need administrator status "
        "with Invite Users permission. Drops remain paused in those groups until fixed."
    )


async def _group_users(bot, chat_id: int) -> tuple[list[tuple[int, str]], int, int, int]:
    usage_counts: dict[int, int] = {}
    async for row in db.group_daily.find({"chat_id": int(chat_id)}, {"gatherers": 1}):
        for raw_id, raw_count in (row.get("gatherers") or {}).items():
            if str(raw_id).isdigit():
                user_id = int(raw_id)
                try:
                    usage_counts[user_id] = usage_counts.get(user_id, 0) + max(0, int(raw_count or 0))
                except (TypeError, ValueError):
                    usage_counts.setdefault(user_id, 0)

    if not usage_counts:
        return [], 0, 0, 0

    # Verify the most active historical gatherers first, within a bounded API budget.
    ranked_ids = sorted(usage_counts.items(), key=lambda item: (-item[1], item[0]))
    ids_to_check = [user_id for user_id, _count in ranked_ids[:500]]
    users: dict[int, dict] = {}
    async for user in db.users.find(
        {"user_id": {"$in": ids_to_check}},
        {"user_id": 1, "first_name": 1, "last_name": 1, "display_name": 1},
    ):
        users[int(user["user_id"])] = user

    semaphore = asyncio.Semaphore(8)
    active_ids: list[int] = []
    telegram_users: dict[int, object] = {}

    async def still_member(user_id: int) -> None:
        async with semaphore:
            try:
                member = await bot.get_chat_member(int(chat_id), int(user_id))
            except Exception:
                return
            telegram_users[user_id] = member.user
            is_member = member.status in {
                ChatMemberStatus.MEMBER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.CREATOR,
            } or (
                member.status == ChatMemberStatus.RESTRICTED
                and bool(getattr(member, "is_member", False))
            )
            if is_member:
                active_ids.append(user_id)

    # Bound Bot API work in very large groups; all unique gatherers still
    # contribute to the historical "used the bot" count.
    await asyncio.gather(*(still_member(user_id) for user_id in ids_to_check))
    display_ids = sorted(active_ids, key=lambda user_id: (-usage_counts.get(user_id, 0), user_id))
    lines = []
    for user_id in display_ids[:45]:
        telegram_user = telegram_users.get(user_id)
        if telegram_user and time.monotonic() - memory.identity_sync.get(user_id, 0.0) >= 45:
            try:
                await sync_user_identity(telegram_user)
                users[user_id] = {
                    "user_id": user_id,
                    "first_name": telegram_user.first_name,
                    "last_name": telegram_user.last_name,
                    "display_name": " ".join(
                        part for part in (telegram_user.first_name or "", telegram_user.last_name or "") if part
                    ),
                }
            except Exception:
                log.exception("could not refresh group user identity %s", user_id)
        user = users.get(user_id) or {}
        name = user.get("display_name") or " ".join(
            part for part in (user.get("first_name") or "", user.get("last_name") or "") if part
        ) or str(user_id)
        lines.append((user_id, name))
    return lines, len(active_ids), len(usage_counts), len(ids_to_check)


@router.message(Command("groupinfo"))
async def group_info_command(message: Message, command: CommandObject) -> None:
    if not await gate(message, "groupmanagement"):
        return
    raw = (command.args or "").strip()
    if not raw.removeprefix("-").isdigit():
        await message.reply("Use /groupinfo -1001234567890 with a numeric group ID.")
        return
    chat_id = int(raw)
    try:
        chat = await message.bot.get_chat(chat_id)
        member_count = int(await message.bot.get_chat_member_count(chat_id))
    except Exception as exc:
        await message.reply(f"Couldn't read that group: <code>{esc(exc)}</code>")
        return

    invite_url = None
    invite_source = ""
    if chat.username:
        invite_url = f"https://t.me/{chat.username}"
        invite_source = "Public"
    else:
        stored = await db.chats.find_one({"chat_id": chat_id}, {"invite_link": 1})
        cached_link = (stored or {}).get("invite_link")
        current_link = getattr(chat, "invite_link", None)
        if current_link:
            invite_url = current_link
            invite_source = "Current private invite link"
            await db.chats.update_one(
                {"chat_id": chat_id},
                {"$set": {"invite_link": current_link, "invite_link_updated_at": utcnow()}},
                upsert=True,
            )
        elif cached_link:
            invite_url = cached_link
            invite_source = "Stored private invite link"
        elif await has_invite_rights(message.bot, chat_id, force=True):
            try:
                invite_url = await message.bot.export_chat_invite_link(chat_id)
                invite_source = "New private invite link"
                await db.chats.update_one(
                    {"chat_id": chat_id},
                    {"$set": {"invite_link": invite_url, "invite_link_updated_at": utcnow()}},
                    upsert=True,
                )
            except Exception:
                invite_source = "Could not create a link"

    today = today_utc()
    today_stats = await db.group_daily.find_one({"chat_id": chat_id, "date": today}) or {}
    totals = await db.group_daily.aggregate([
        {"$match": {"chat_id": chat_id}},
        {"$group": {"_id": None, "drops": {"$sum": "$drops"}, "gathers": {"$sum": "$caught"}}},
    ]).to_list(1)
    total_stats = totals[0] if totals else {"drops": 0, "gathers": 0}
    tracked_users, active_users, historical_users, checked_users = await _group_users(message.bot, chat_id)
    invite_allowed, rights_text = await describe_invite_status(message.bot, chat_id)

    link_line = f'<a href="{esc(invite_url)}">{esc(invite_source or "Open group")}</a>' if invite_url else f"<i>{esc(invite_source or 'No invite link available')}</i>"
    lines = [
        f"╭──「 ✦ ɢʀᴏᴜᴘ ɪɴғᴏ 」",
        f"├─ <b>{esc(chat.title or str(chat_id))}</b>",
        f"├─ 🆔 <code>{chat_id}</code>",
        f"├─ 👥 Members: <b>{member_count:,}</b>",
        f"├─ 🔗 Invite: {link_line}",
        f"├─ 🛡 Invite permission: <b>{'Yes' if invite_allowed else 'No'}</b>",
        f"├─ 📊 Today ({today} UTC): <b>{int(today_stats.get('drops') or 0)}</b> drops · <b>{int(today_stats.get('caught') or 0)}</b> gathers",
        f"├─ 📈 All time: <b>{int(total_stats.get('drops') or 0)}</b> drops · <b>{int(total_stats.get('gathers') or 0)}</b> gathers",
        f"├─ 🤖 Bot users: <b>{active_users:,}</b> verified current members "
        f"(checked {checked_users:,}/{historical_users:,} historical gatherers)",
    ]
    if not invite_allowed:
        lines.append(f"├─ ⚠️ <i>{esc(rights_text)}</i>")
        lines.append("├─ <i>Member verification may be incomplete unless the bot is an administrator.</i>")
    if historical_users > checked_users:
        lines.append(f"├─ <i>Verification was capped at {checked_users:,} users for this report.</i>")
    if tracked_users:
        lines.append("├─ <b>Tracked users · current members</b>")
        lines.extend(f"│  ├─ {user_link(user_id, name)}" for user_id, name in tracked_users)
        if active_users > len(tracked_users):
            lines.append(f"│  ╰─ and {active_users - len(tracked_users)} more…")
    elif active_users == 0:
        lines.append("╰─ <i>No current group members with recorded gathers yet.</i>")
    await message.reply(clip("\n".join(lines), 3900), disable_web_page_preview=True)
