from __future__ import annotations
import html, re, secrets
from urllib.parse import quote
from datetime import timedelta
from decimal import Decimal
from aiogram import Router, F
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton as _TelegramInlineKeyboardButton, WebAppInfo, CopyTextButton
from pymongo import DESCENDING
import config
from nova.core.db import users, admin_wizards, admin_access, admin_logs, settings, characters, collections, current_drops
from nova.core.identity import ensure_player
from nova.core.admin import admin_permissions, grant_admin, revoke_admin, list_admins, admin_info, admin_give, admin_burn
from nova.core.wallet import wallet_snapshot, wallet_snapshot_from_doc
from nova.core.identity import new_wallet_address
from nova.core.money import amount, fmt, dec
from nova.core.settings import get_settings
from nova.core.logging import admin_activity
from nova.core.time import utcnow
from nova.core.media_fingerprint import find_character_matches, fingerprint_message_media
from nova.core.presentation import small_caps_html, small_caps_text
from nova.core.security import require_active
from fastapi import HTTPException

router = Router(name="nova-bot")


def InlineKeyboardButton(*args, **kwargs):
    """Apply Unicode small caps to every inline-keyboard label."""
    if "text" in kwargs:
        kwargs["text"] = small_caps_text(kwargs["text"])
    elif args:
        args = (small_caps_text(args[0]), *args[1:])
    return _TelegramInlineKeyboardButton(*args, **kwargs)


async def _send(target, text: str, *, method: str = "answer", **kwargs):
    """Send/edit HTML bot text in small caps, preserving code/pre literals."""
    return await getattr(target, method)(small_caps_html(text), **kwargs)


async def _callback_notice(callback: CallbackQuery, text: str | None = None, **kwargs):
    return await callback.answer(small_caps_text(text) if text else None, **kwargs)


def _url_key(text: str) -> str:
    return html.escape(str(text or "—"))

def _glass(text: str, url: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, url=url)

def _is_owner(uid: int) -> bool:
    return int(uid) == int(config.OWNER_ID or -1)

async def _has(uid: int, permission: str) -> bool:
    return _is_owner(uid) or permission in await admin_permissions(uid)

def _webapp_url(wallet_address: str | None = None) -> str:
    if not config.BOT_USERNAME:
        return config.WEBAPP_URL
    if wallet_address:
        return f"https://t.me/{quote(config.BOT_USERNAME, safe='')}/{quote(config.WEBAPP_SHORT_NAME, safe='')}?startapp=payto_{quote(wallet_address, safe='')}"
    return config.WEBAPP_URL

def _profile_line(user: dict | None, user_id: int) -> str:
    user = user or {}
    name = user.get("display_name") or user.get("first_name") or "Player"
    username = f"@{user['username']}" if user.get("username") else "—"
    return f"<b>{html.escape(name)}</b>\nID: <code>{int(user_id)}</code>\nUsername: {html.escape(username)}"

def _admin_panel_text(target: dict, user_id: int, permissions: set[str], title: str = "Nova Admin access") -> str:
    flags = "\n".join(f"{'✅' if name in permissions else '✕'}  <code>{name}</code>" for name in ("ngive", "nburn", "ninfo"))
    return f"<b>{title}</b>\n\n{_profile_line(target, user_id)}\n\n<b>Permission selection</b>\n{flags}\n\n<i>Select permissions, then save. Only the owner can edit this panel.</i>"

async def _get_target(user_id: int) -> dict:
    return await users().find_one({"user_id": int(user_id)}, {"first_name": 1, "last_name": 1, "display_name": 1, "username": 1, "nova.wallet_address": 1}) or {}

async def _new_wizard(kind: str, owner_id: int, data: dict) -> str:
    token = secrets.token_urlsafe(8)
    await admin_wizards().insert_one({"_id": token, "kind": kind, "owner_id": int(owner_id), "data": data, "created_at": utcnow(), "expires_at": utcnow() + timedelta(minutes=15)})
    return token

async def _admin_wizard_keyboard(token: str, permissions: set[str], can_edit: bool = True) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{'✅' if 'ngive' in permissions else '✕'} nGive", callback_data=f"naw:toggle:{token}:ngive"),
         InlineKeyboardButton(text=f"{'✅' if 'nburn' in permissions else '✕'} nBurn", callback_data=f"naw:toggle:{token}:nburn"),
         InlineKeyboardButton(text=f"{'✅' if 'ninfo' in permissions else '✕'} nInfo", callback_data=f"naw:toggle:{token}:ninfo")],
        [InlineKeyboardButton(text="💾 Save changes", callback_data=f"naw:save:{token}"),
         InlineKeyboardButton(text="Cancel", callback_data=f"naw:cancel:{token}")],
    ])

@router.message(Command("start"))
async def start(message: Message):
    tg = message.from_user
    if not tg:
        return
    user = await ensure_player({"id": tg.id, "first_name": tg.first_name, "last_name": tg.last_name, "username": tg.username, "photo_url": None})
    wallet = wallet_snapshot_from_doc(user)
    text = (
        "<b>✦ ɴᴏᴠᴀ · ᴘʟᴀʏᴇʀ ᴄᴜʀʀᴇɴᴄʏ</b>\n\n"
        "Your universal in-game wallet for player-to-player transfers, card trading and rewards. "
        "Your wallet address is permanent and your available balance is shown in NOVA.\n\n"
        f"<b>Wallet</b>  <code>{wallet['wallet_address']}</code>\n"
        f"<b>Available</b>  <code>{fmt(wallet['balance'])} NOVA</code>\n\n"
        "Open the Mini App for the full Nova experience."
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✦ ᴏᴘᴇɴ ɴᴏᴠᴀ", web_app=WebAppInfo(url=config.WEBAPP_URL))],
        [_glass("ᴄᴏᴍᴍᴜɴɪᴛʏ ɢʀᴏᴜᴘ", config.MAIN_GROUP_URL), _glass("ᴜᴘᴅᴀᴛᴇs ᴄʜᴀɴɴᴇʟ", config.UPDATES_CHANNEL_URL)],
        [_glass("ᴍᴀɪɴ ɢᴀᴍᴇ ʙᴏᴛ", config.MAIN_BOT_URL)],
        [_glass("Pay this wallet", _webapp_url(wallet["wallet_address"]))],
    ])
    await _send(message, text, method="reply", reply_markup=keyboard, disable_web_page_preview=True)

@router.message(Command("help"))
async def help_command(message: Message):
    text = (
        "<b>✦ ɴᴏᴠᴀ · ʜᴇʟᴘ ᴄᴇɴᴛᴇʀ</b>\n\n"
        "<code>/start</code> — Open Nova and register your wallet\n"
        "<code>/nova</code> — View your wallet address and balance\n"
        "<code>/help</code> — Show this guide\n"
        "<code>/na</code> — Reply to a Gather image/media, or forward an image to identify its card\n\n"
        "Use the Mini App for transfers, Marketplace, Auctions, Daily Reward, Airdrops and Leaderboards.\n"
        "Every wallet uses a fixed 32-character address and balances are handled to 2 decimal places."
    )
    uid = message.from_user.id if message.from_user else 0
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Open Mini App", web_app=WebAppInfo(url=config.WEBAPP_URL))]])
    if _is_owner(uid) or await admin_permissions(uid):
        keyboard.inline_keyboard.append([InlineKeyboardButton(text="Admin command guide", callback_data="nhelp:admin")])
    await _send(message, text, reply_markup=keyboard)

@router.callback_query(F.data == "nhelp:admin")
async def admin_help(callback: CallbackQuery):
    uid = callback.from_user.id
    if not (_is_owner(uid) or await admin_permissions(uid)):
        await _callback_notice(callback, "You do not have Nova admin access", show_alert=True)
        return
    text = (
        "<b>✦ ɴᴏᴠᴀ · ᴀᴅᴍɪɴ ᴄᴏᴍᴍᴀɴᴅs</b>\n\n"
        "<code>/ngive &lt;amount&gt;</code> — Reply to a player, or use <code>/ngive &lt;user_id&gt; &lt;amount&gt;</code>\n"
        "<code>/nburn &lt;amount&gt;</code> — Reply to a player, or use <code>/nburn &lt;user_id&gt; &lt;amount&gt;</code>\n"
        "<code>/ninfo &lt;user_id|wallet_address&gt;</code> — Inspect a player and reset their wallet\n\n"
    )
    if _is_owner(uid):
        text += (
            "<b>Owner only</b>\n"
            "<code>/naddadmin &lt;user_id&gt;</code> — Grant configurable access\n"
            "<code>/nremoveadmin &lt;user_id&gt;</code> — Remove Nova admin access\n"
            "<code>/nadminlist</code> — List and edit Nova admins\n"
            "<code>/nadmininfo &lt;user_id&gt;</code> — Review admin activity\n"
            "<code>/burnallusers</code> — One-time zeroing of all Nova wallet balances (three confirmations)\n"
        )
    await _send(callback.message, text)
    await _callback_notice(callback)

@router.message(Command("nova"))
async def nova_wallet(message: Message):
    tg = message.from_user
    if not tg:
        return
    user = await ensure_player({"id": tg.id, "first_name": tg.first_name, "last_name": tg.last_name, "username": tg.username})
    wallet = wallet_snapshot_from_doc(user)
    text = (
        f"💠 <b>Balance</b>\n<code>{fmt(wallet['balance'])} NOVA</code>\n\n"
        f"🔑 <b>Wallet address</b>\n<code>{wallet['wallet_address']}</code>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="↗ Open transfer to this wallet", url=_webapp_url(wallet["wallet_address"]))
    ]])
    await _send(message, text, method="reply", reply_markup=keyboard, disable_web_page_preview=True)

@router.message(F.text.regexp(re.compile(r"(?i)^/naddadmin(?:@\w+)?(?:\s+\d+)?$")))
async def add_admin_command(message: Message):
    uid = message.from_user.id if message.from_user else 0
    if not _is_owner(uid):
        await _send(message, "Only the project owner can add Nova admins.", method="reply")
        return
    parts = (message.text or "").split()
    target_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else (message.reply_to_message.from_user.id if message.reply_to_message and message.reply_to_message.from_user else None)
    if not target_id:
        await _send(message, "Usage: <code>/naddadmin &lt;user_id&gt;</code> or reply to a player's message with <code>/naddadmin</code>.", method="reply")
        return
    target = await _get_target(target_id)
    if not target:
        await _send(message, "Player not found. They must first exist in the main Game Bot database.", method="reply")
        return
    current = await admin_access().find_one({"user_id": int(target_id)})
    permissions = set(current.get("permissions") or []) if current else set()
    token = await _new_wizard("grant_admin", uid, {"target_id": int(target_id), "permissions": sorted(permissions)})
    await _send(message, _admin_panel_text(target, target_id, permissions), method="reply", reply_markup=await _admin_wizard_keyboard(token, permissions))

@router.message(F.text.regexp(re.compile(r"(?i)^/nremoveadmin(?:@\w+)?(?:\s+\d+)?$")))
async def remove_admin_command(message: Message):
    uid = message.from_user.id if message.from_user else 0
    if not _is_owner(uid):
        await _send(message, "Only the project owner can remove Nova admins.", method="reply")
        return
    parts = (message.text or "").split()
    target_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else (message.reply_to_message.from_user.id if message.reply_to_message and message.reply_to_message.from_user else None)
    if not target_id:
        await _send(message, "Usage: <code>/nremoveadmin &lt;user_id&gt;</code> or reply to the player's message.", method="reply")
        return
    current = await admin_access().find_one({"user_id": int(target_id), "active": True})
    if not current:
        await _send(message, "This user is not a Nova admin.", method="reply")
        return
    target = await _get_target(target_id)
    token = await _new_wizard("remove_admin", uid, {"target_id": int(target_id)})
    text = f"<b>Confirm admin removal</b>\n\n{_profile_line(target, target_id)}\nPermissions: <code>{', '.join(current.get('permissions') or []) or 'none'}</code>\n\nRemove this Nova admin?"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Confirm removal", callback_data=f"nrm:yes:{token}"), InlineKeyboardButton(text="Cancel", callback_data=f"nrm:no:{token}")]])
    await _send(message, text, method="reply", reply_markup=keyboard)

@router.message(F.text.regexp(re.compile(r"(?i)^/nadminlist(?:@\w+)?$")))
async def admin_list_command(message: Message):
    uid = message.from_user.id if message.from_user else 0
    if not _is_owner(uid):
        await _send(message, "Only the project owner can list Nova admins.", method="reply")
        return
    rows = await list_admins()
    if not rows:
        await _send(message, "<b>Nova Admins</b>\n\nNo Nova admins have been assigned yet.", method="reply")
        return
    buttons = []
    for row in rows:
        name = row.get("display_name") or "Player"
        buttons.append([InlineKeyboardButton(text=f"{name} · {row['user_id']}", callback_data=f"nlist:view:{row['user_id']}")])
    await _send(message, f"<b>✦ Nova Admins</b>\n\nSelect an admin to view or edit their permissions.\nTotal: <b>{len(rows)}</b>", method="reply", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

@router.callback_query(F.data.startswith("nlist:view:"))
async def list_admin_view(callback: CallbackQuery):
    if not _is_owner(callback.from_user.id):
        await _callback_notice(callback, "Owner access required", show_alert=True); return
    target_id = int(callback.data.rsplit(":", 1)[1])
    row = await admin_access().find_one({"user_id": target_id, "active": True})
    if not row:
        await _callback_notice(callback, "Admin no longer exists", show_alert=True); return
    target = await _get_target(target_id)
    permissions = set(row.get("permissions") or [])
    token = await _new_wizard("edit_admin", callback.from_user.id, {"target_id": target_id, "permissions": sorted(permissions)})
    await _send(callback.message, _admin_panel_text(target, target_id, permissions, "Nova Admin · Permission editor"), reply_markup=await _admin_wizard_keyboard(token, permissions))
    await _callback_notice(callback)

@router.callback_query(F.data.startswith("naw:"))
async def admin_wizard_callback(callback: CallbackQuery):
    parts = callback.data.split(":")
    action, token = parts[1], parts[2]
    row = await admin_wizards().find_one({"_id": token, "owner_id": callback.from_user.id, "expires_at": {"$gt": utcnow()}})
    if not _is_owner(callback.from_user.id) or not row:
        await _callback_notice(callback, "This panel has expired", show_alert=True); return
    data = row["data"]
    permissions = set(data.get("permissions") or [])
    if action == "toggle":
        permission = parts[3]
        if permission in permissions: permissions.remove(permission)
        else: permissions.add(permission)
        data["permissions"] = sorted(permissions)
        await admin_wizards().update_one({"_id": token}, {"$set": {"data": data}})
        target = await _get_target(int(data["target_id"]))
        await _send(callback.message, _admin_panel_text(target, data["target_id"], permissions), reply_markup=await _admin_wizard_keyboard(token, permissions))
        await _callback_notice(callback)
    elif action == "save":
        target_id = int(data["target_id"])
        if row["kind"] in {"grant_admin", "edit_admin"}:
            await grant_admin(target_id, sorted(permissions), callback.from_user.id)
            await _send(callback.message, f"<b>Saved.</b>\n\nNova admin access updated for <code>{target_id}</code>.\nPermissions: <code>{', '.join(sorted(permissions)) or 'none'}</code>", method="edit_text")
        await admin_wizards().delete_one({"_id": token})
        await _callback_notice(callback, "Saved")
    elif action == "cancel":
        await admin_wizards().delete_one({"_id": token})
        await _send(callback.message, "Admin configuration cancelled. No changes were saved.", method="edit_text")
        await _callback_notice(callback, "Cancelled")

@router.callback_query(F.data.startswith("nrm:"))
async def remove_admin_callback(callback: CallbackQuery):
    if not _is_owner(callback.from_user.id):
        await _callback_notice(callback, "Owner access required", show_alert=True); return
    _, action, token = callback.data.split(":", 2)
    row = await admin_wizards().find_one({"_id": token, "owner_id": callback.from_user.id, "kind": "remove_admin", "expires_at": {"$gt": utcnow()}})
    if not row:
        await _callback_notice(callback, "Panel expired", show_alert=True); return
    if action == "yes":
        await revoke_admin(int(row["data"]["target_id"]), callback.from_user.id)
        await _send(callback.message, f"Nova admin <code>{row['data']['target_id']}</code> has been removed.", method="edit_text")
    else:
        await _send(callback.message, "Admin removal cancelled.", method="edit_text")
    await admin_wizards().delete_one({"_id": token})
    await _callback_notice(callback)

@router.message(F.text.regexp(re.compile(r"(?i)^/nadmininfo(?:@\w+)?\s+\d+$")))
async def admin_info_command(message: Message):
    if not _is_owner(message.from_user.id):
        await _send(message, "Only the project owner can inspect Nova admin logs.", method="reply"); return
    target_id = int((message.text or "").split()[1])
    info = await admin_info(target_id)
    if not info["count"]:
        await _send(message, f"No retained Nova activity found for <code>{target_id}</code>.", method="reply"); return
    buttons = []
    for action, count in sorted(info["categories"].items()):
        buttons.append([InlineKeyboardButton(text=f"{action} · {count}", callback_data=f"ninfo:{target_id}:{action[:30]}")])
    await _send(message, f"<b>Nova Admin Activity</b>\nAdmin: <code>{target_id}</code>\nRetained records: <b>{info['count']}</b>\n\nSelect a category:", method="reply", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

@router.callback_query(F.data.startswith("ninfo:"))
async def admin_info_category(callback: CallbackQuery):
    if not _is_owner(callback.from_user.id):
        await _callback_notice(callback, "Owner access required", show_alert=True); return
    _, target_s, category = callback.data.split(":", 2)
    rows = await admin_logs().find({"admin_id": int(target_s), "action": category}).sort("created_at", DESCENDING).limit(30).to_list(length=30)
    lines = [f"<b>{html.escape(category)}</b> · {len(rows)} recent records"]
    for row in rows:
        details = row.get("details") or {}
        at = row.get("created_at")
        at_text = at.strftime("%Y-%m-%d %H:%M UTC") if at else "—"
        desc = " · ".join(f"{html.escape(str(k))}: {html.escape(str(v))}" for k, v in details.items())
        lines.append(f"\n<code>{at_text}</code>\n{desc}")
    await _send(callback.message, "\n".join(lines)[:3900])
    await _callback_notice(callback)

async def _parse_admin_target_amount(message: Message) -> tuple[int, Decimal] | None:
    parts = (message.text or "").split()
    if message.reply_to_message and message.reply_to_message.from_user:
        if len(parts) != 2:
            return None
        return int(message.reply_to_message.from_user.id), amount(parts[1])
    if len(parts) != 3 or not parts[1].isdigit():
        return None
    return int(parts[1]), amount(parts[2])

async def _financial_preview(message: Message, action: str):
    admin_id = message.from_user.id
    if not await _has(admin_id, action):
        await _send(message, f"You do not have the <code>{action}</code> permission.", method="reply"); return
    try:
        await require_active(admin_id)
    except HTTPException as exc:
        await _send(message, html.escape(str(exc.detail)))
        return
    try:
        parsed = await _parse_admin_target_amount(message)
    except ValueError:
        parsed = None
    if not parsed:
        await _send(message, f"Usage: <code>/{action} &lt;amount&gt;</code> as a reply, or <code>/{action} &lt;user_id&gt; &lt;amount&gt;</code>.", method="reply"); return
    target_id, value = parsed
    if value <= 0:
        await _send(message, "Amount must be greater than zero.", method="reply"); return
    target = await _get_target(target_id)
    if not target:
        await _send(message, "Target player not found in the main Game Bot database.", method="reply"); return
    token = await _new_wizard(action, admin_id, {"target_id": target_id, "amount": str(value)})
    verb = "mint to" if action == "ngive" else "move from the player's wallet to Nova Treasury"
    text = f"<b>Confirm Nova {action}</b>\n\n{_profile_line(target, target_id)}\n\nAmount: <b>{fmt(value)} NOVA</b>\nAction: {verb}\n\nThis operation will be logged."
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Confirm", callback_data=f"nfin:yes:{token}"), InlineKeyboardButton(text="Cancel", callback_data=f"nfin:no:{token}")]])
    await _send(message, text, method="reply", reply_markup=keyboard)

@router.message(F.text.regexp(re.compile(r"(?i)^/ngive(?:@\w+)?(?:\s+.*)?$")))
async def ngive_command(message: Message):
    await _financial_preview(message, "ngive")

@router.message(F.text.regexp(re.compile(r"(?i)^/nburn(?:@\w+)?(?:\s+.*)?$")))
async def nburn_command(message: Message):
    await _financial_preview(message, "nburn")

@router.callback_query(F.data.startswith("nfin:"))
async def financial_confirm(callback: CallbackQuery):
    _, action, token = callback.data.split(":", 2)
    row = await admin_wizards().find_one({"_id": token, "owner_id": callback.from_user.id, "expires_at": {"$gt": utcnow()}})
    if not row:
        await _callback_notice(callback, "This confirmation has expired", show_alert=True); return
    if action == "no":
        await admin_wizards().delete_one({"_id": token})
        await _send(callback.message, "Operation cancelled. No balance was changed.", method="edit_text")
        await _callback_notice(callback, "Cancelled"); return
    permission = row["kind"]
    if not await _has(callback.from_user.id, permission):
        await _callback_notice(callback, "Your permission was removed", show_alert=True); return
    target_id = int(row["data"]["target_id"])
    value = amount(row["data"]["amount"])
    # Acknowledge the Telegram callback before database settlement so the UI
    # reacts instantly; the final status is then edited into the preview card.
    await _callback_notice(callback, "Processing securely…")
    await _send(callback.message, "<b>Processing securely…</b>\n\nThe wallet operation is being verified and recorded.", method="edit_text")
    try:
        result = await admin_give(target_id, value, callback.from_user.id, token) if permission == "ngive" else await admin_burn(target_id, value, callback.from_user.id, token)
        await admin_wizards().delete_one({"_id": token})
        await _send(callback.message, f"<b>Completed.</b>\n\nPlayer: <code>{target_id}</code>\nAmount: <b>{fmt(value)} NOVA</b>\nOperation: <code>{result['operation_id']}</code>", method="edit_text")
    except Exception as exc:
        # Keep the same operation token available for a safe retry. Wallet
        # settlement is idempotent, so this never creates a second debit/credit.
        retry_keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="↻ Retry same operation", callback_data=f"nfin:yes:{token}")
        ]])
        await _send(
            callback.message,
            f"<b>Operation not confirmed yet.</b>\n\n{html.escape(str(exc)[:350])}\n\n"
            "You can retry with the same operation ID. It is idempotent and will not apply the balance change twice.",
            method="edit_text", reply_markup=retry_keyboard,
        )


# ---------------------- Player management (/ninfo) ----------------------
async def _find_player(selector: str) -> dict | None:
    value = (selector or "").strip()
    if value.startswith("nova_"):
        return await users().find_one({"nova.wallet_address": value})
    if value.isdigit():
        return await users().find_one({"user_id": int(value)})
    return None


def _player_info_text(doc: dict) -> str:
    nova = doc.get("nova") or {}
    uid = int(doc.get("user_id") or 0)
    display = doc.get("display_name") or " ".join(x for x in (doc.get("first_name"), doc.get("last_name")) if x) or "Player"
    harem_count = len(doc.get("harem") or [])
    club = nova.get("club") or {}
    expiry = club.get("expires_at")
    expiry_text = expiry.strftime("%Y-%m-%d %H:%M UTC") if hasattr(expiry, "strftime") else "—"
    return (
        "<b>✦ PLAYER MANAGEMENT</b>\n\n"
        f"<b>{html.escape(str(display))}</b>\n"
        f"User ID: <code>{uid}</code>\n"
        f"Username: <code>@{html.escape(str(doc.get('username') or '—'))}</code>\n"
        f"Wallet: <code>{html.escape(str(nova.get('wallet_address') or '—'))}</code>\n\n"
        f"Available: <b>{fmt(nova.get('balance', 0))} NOVA</b>\n"
        f"Locked: <b>{fmt(nova.get('locked_balance', 0))} NOVA</b>\n"
        f"Cashback: <b>{fmt(nova.get('cashback_balance', 0))} NOVA</b>\n"
        f"Cards in Harem: <b>{harem_count}</b>\n"
        f"Nova Club expiry: <code>{expiry_text}</code>\n"
        f"Created: <code>{str(doc.get('created_at') or '—')[:32]}</code>\n"
        f"Ban status: <code>{'banned' if doc.get('ban') else 'not banned'}</code>"
    )


@router.message(Command("ninfo"))
async def ninfo_command(message: Message):
    uid = message.from_user.id if message.from_user else 0
    if not await _has(uid, "ninfo"):
        await _send(message, "You do not have the <code>ninfo</code> permission.", method="reply")
        return
    parts = (message.text or "").split(maxsplit=1)
    selector = parts[1].strip() if len(parts) > 1 else ""
    if not selector and message.reply_to_message and message.reply_to_message.from_user:
        selector = str(message.reply_to_message.from_user.id)
    if not selector:
        await _send(message, "Usage: <code>/ninfo &lt;user_id|wallet_address&gt;</code> or reply to a player's message.", method="reply")
        return
    doc = await _find_player(selector)
    if not doc:
        await _send(message, "Player was not found in the shared Game Bot database.", method="reply")
        return
    target_id = int(doc["user_id"])
    token = await _new_wizard("ninfo_wallet_reset", uid, {"target_id": target_id})
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="♻ Reset Nova wallet", callback_data=f"nusr:reset:{token}")],
    ])
    await _send(message, _player_info_text(doc), method="reply", reply_markup=keyboard)


@router.callback_query(F.data.startswith("nusr:reset:"))
async def ninfo_reset_preview(callback: CallbackQuery):
    uid = callback.from_user.id
    if not await _has(uid, "ninfo"):
        await _callback_notice(callback, "You do not have the ninfo permission", show_alert=True)
        return
    token = callback.data.rsplit(":", 1)[1]
    row = await admin_wizards().find_one({"_id": token, "owner_id": uid, "kind": "ninfo_wallet_reset", "expires_at": {"$gt": utcnow()}})
    if not row:
        await _callback_notice(callback, "This panel has expired", show_alert=True)
        return
    target_id = int(row["data"]["target_id"])
    target = await users().find_one({"user_id": target_id})
    if not target:
        await _callback_notice(callback, "Player no longer exists", show_alert=True)
        return
    text = (
        "<b>Confirm Nova wallet reset</b>\n\n" + _player_info_text(target) +
        "\n\n<i>This replaces the wallet address and sets available, locked, and cashback balances to zero. Cards and Game Bot data are not changed.</i>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⚠ Confirm reset", callback_data=f"nusr:yes:{token}"),
        InlineKeyboardButton(text="Cancel", callback_data=f"nusr:no:{token}"),
    ]])
    await _send(callback.message, text, method="edit_text", reply_markup=keyboard)
    await _callback_notice(callback)


@router.callback_query(F.data.regexp(re.compile(r"^nusr:(?:yes|no):")))
async def ninfo_reset_confirm(callback: CallbackQuery):
    uid = callback.from_user.id
    if not await _has(uid, "ninfo"):
        await _callback_notice(callback, "You do not have the ninfo permission", show_alert=True)
        return
    _, action, token = callback.data.split(":", 2)
    row = await admin_wizards().find_one({"_id": token, "owner_id": uid, "kind": "ninfo_wallet_reset", "expires_at": {"$gt": utcnow()}})
    if not row:
        await _callback_notice(callback, "This confirmation has expired", show_alert=True)
        return
    target_id = int(row["data"]["target_id"])
    if action == "no":
        await admin_wizards().delete_one({"_id": token})
        await _send(callback.message, "Wallet reset cancelled. No data was changed.", method="edit_text")
        await _callback_notice(callback, "Cancelled")
        return
    from bson.decimal128 import Decimal128
    from pymongo.errors import DuplicateKeyError
    changed = False
    new_address = None
    for _ in range(6):
        new_address = new_wallet_address()
        try:
            result = await users().update_one(
                {"user_id": target_id, "nova.wallet_address": {"$type": "string"}},
                {"$set": {
                    "nova.wallet_address": new_address,
                    "nova.balance": Decimal128("0.00"),
                    "nova.locked_balance": Decimal128("0.00"),
                    "nova.cashback_balance": Decimal128("0.00"),
                    "nova.wallet_reset_at": utcnow(),
                    "nova.wallet_reset_by": uid,
                }},
            )
        except DuplicateKeyError:
            continue
        changed = result.modified_count == 1
        break
    if not changed:
        await _callback_notice(callback, "Wallet reset could not be applied", show_alert=True)
        return
    await admin_activity(uid, "ninfo_wallet_reset", {"target_user_id": target_id, "new_wallet": new_address})
    from nova.core.logging import transaction_log
    await transaction_log("Admin wallet reset", {"Admin": uid, "Target": target_id, "New wallet": new_address})
    await admin_wizards().delete_one({"_id": token})
    await _send(callback.message, f"<b>Wallet reset complete.</b>\nPlayer: <code>{target_id}</code>\nNew wallet: <code>{new_address}</code>\nAll Nova wallet balances were set to zero.", method="edit_text")
    await _callback_notice(callback, "Wallet reset complete")


# ---------------------- One-time owner emergency command ----------------------
_BURNALL_CONFIRM_WORD = "BURN-NOVA-WALLETS"


@router.message(Command("burnallusers"))
async def burnallusers_command(message: Message):
    uid = message.from_user.id if message.from_user else 0
    if not _is_owner(uid):
        await _send(message, "This command is owner-only.", method="reply")
        return
    if message.chat.type != "private":
        await _send(message, "For safety, run /burnallusers in the bot's private chat.", method="reply")
        return
    await settings().update_one({"_id": "burnallusers_once"}, {"$setOnInsert": {"status": "available", "created_at": utcnow()}}, upsert=True)
    flag = await settings().find_one({"_id": "burnallusers_once"}) or {}
    if flag.get("status") == "completed":
        await _send(message, "<b>Locked:</b> /burnallusers has already been used once and cannot be run again.", method="reply")
        return
    # A process crash after the final confirmation may leave the one-time flag
    # in `running`. Resetting only this marker is safe because zeroing balances
    # is idempotent; the owner must pass the complete three-step flow again.
    if flag.get("status") == "running":
        await settings().update_one(
            {"_id": "burnallusers_once", "status": "running"},
            {"$set": {"status": "available", "recovered_at": utcnow()}, "$unset": {"token": ""}},
        )
    token = await _new_wizard("burnallusers_step1", uid, {})
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⚠ Continue", callback_data=f"nba:step1:{token}"),
        InlineKeyboardButton(text="Cancel", callback_data=f"nba:cancel:{token}"),
    ]])
    await _send(message,
        "<b>ONE-TIME WALLET ZEROING</b>\n\nThis will set every player's available Nova, locked Nova, and Cashback wallet balance to <b>0</b>. Wallet addresses, cards, and the main Game Bot database remain intact. This cannot be undone.\n\nContinue to the next confirmation?",
        method="reply", reply_markup=keyboard)


@router.callback_query(F.data.startswith("nba:"))
async def burnallusers_callback(callback: CallbackQuery):
    if not _is_owner(callback.from_user.id):
        await _callback_notice(callback, "Owner access required", show_alert=True)
        return
    _, action, token = callback.data.split(":", 2)
    row = await admin_wizards().find_one({"_id": token, "owner_id": callback.from_user.id, "expires_at": {"$gt": utcnow()}})
    if not row:
        await _callback_notice(callback, "This confirmation has expired", show_alert=True)
        return
    if action == "cancel":
        await admin_wizards().delete_one({"_id": token})
        await _send(callback.message, "Operation cancelled. No wallet was changed.", method="edit_text")
        await _callback_notice(callback, "Cancelled")
        return
    if action == "step1" and row.get("kind") == "burnallusers_step1":
        await admin_wizards().update_one({"_id": token}, {"$set": {"kind": "burnallusers_phrase", "updated_at": utcnow()}})
        await _send(callback.message,
            "<b>SECOND CONFIRMATION</b>\n\nType this exact phrase in this private chat to prove you intend to continue:\n\n<code>BURN-NOVA-WALLETS</code>", method="edit_text")
        await _callback_notice(callback)
        return
    if action == "final" and row.get("kind") == "burnallusers_final":
        flag = await settings().update_one(
            {"_id": "burnallusers_once", "status": "available"},
            {"$set": {"status": "running", "token": token, "started_at": utcnow()}},
        )
        if flag.modified_count != 1:
            await _callback_notice(callback, "This one-time command has already been claimed or completed", show_alert=True)
            return
        try:
            from nova.core.money import mongo
            result = await users().update_many(
                {"nova.wallet_address": {"$type": "string"}},
                {"$set": {
                    "nova.balance": mongo(0),
                    "nova.locked_balance": mongo(0),
                    "nova.cashback_balance": mongo(0),
                    "nova.last_global_burn_at": utcnow(),
                }},
            )
            await settings().update_one({"_id": "burnallusers_once", "token": token}, {"$set": {
                "status": "completed", "completed_at": utcnow(), "wallets_modified": int(result.modified_count),
            }})
            await admin_activity(callback.from_user.id, "burnallusers", {"wallets_modified": int(result.modified_count), "scope": "Nova wallet balances only"})
            from nova.core.logging import transaction_log
            await transaction_log("One-time all-player wallet zeroing", {"Owner": callback.from_user.id, "Wallets modified": int(result.modified_count), "Action": "available/locked/cashback balances set to zero"})
            await admin_wizards().delete_one({"_id": token})
            await _send(callback.message, f"<b>Completed.</b>\n\nWallet documents updated: <b>{result.modified_count}</b>\nAll Nova balances are now zero. The one-time command is permanently locked.", method="edit_text")
            await _callback_notice(callback, "Completed")
        except Exception:
            await settings().update_one({"_id": "burnallusers_once", "token": token, "status": "running"}, {"$set": {"status": "available"}, "$unset": {"token": ""}})
            raise


@router.message(F.chat.type == "private", F.text)
async def burnallusers_phrase_handler(message: Message):
    # The confirmation phrase is ordinary text, not a command. Use a broad
    # private-text handler and explicitly skip unless the owner has an active
    # phrase wizard, so normal bot messages and other commands keep flowing.
    if not message.from_user or not _is_owner(message.from_user.id) or message.forward_origin:
        raise SkipHandler
    if (message.text or "").lstrip().startswith("/"):
        raise SkipHandler
    row = await admin_wizards().find_one({
        "owner_id": message.from_user.id, "kind": "burnallusers_phrase",
        "expires_at": {"$gt": utcnow()},
    }).sort("created_at", -1).limit(1).to_list(length=1)
    if not row:
        raise SkipHandler
    wizard = row[0]
    phrase = (message.text or "").strip()
    if not secrets.compare_digest(phrase, _BURNALL_CONFIRM_WORD):
        await _send(message, "Phrase does not match. Nothing was changed. Send the exact phrase shown in the previous message, or wait for the panel to expire.", method="reply")
        return
    changed = await admin_wizards().update_one(
        {"_id": wizard["_id"], "kind": "burnallusers_phrase", "expires_at": {"$gt": utcnow()}},
        {"$set": {"kind": "burnallusers_final", "phrase_confirmed_at": utcnow()}},
    )
    if changed.modified_count != 1:
        await _send(message, "This confirmation expired or was already used. Run /burnallusers again if it is still available.", method="reply")
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔥 FINAL CONFIRM — ZERO ALL WALLETS", callback_data=f"nba:final:{wizard['_id']}"),
        InlineKeyboardButton(text="Cancel", callback_data=f"nba:cancel:{wizard['_id']}"),
    ]])
    await _send(message,
        "<b>FINAL CONFIRMATION</b>\n\nYou have entered the exact confirmation phrase. Press the final button to permanently set all Nova wallet balances to zero. This action is one-time only.",
        method="reply", reply_markup=keyboard)


# ---------------------- Gather drop helper (read-only integration) ----------------------
async def _drop_identity_for_message(chat_id: int, message_id: int) -> tuple[dict, dict, dict] | None:
    # Resolve drop -> character -> collection in one indexed aggregation instead
    # of three sequential DB round-trips. Gather documents remain read-only.
    rows = await current_drops().aggregate([
        {"$match": {"chat_id": int(chat_id), "message_id": int(message_id)}},
        {"$limit": 1},
        {"$lookup": {"from": "characters", "localField": "character_id", "foreignField": "character_id", "as": "_character"}},
        {"$unwind": {"path": "$_character", "preserveNullAndEmptyArrays": True}},
        {"$lookup": {"from": "collections", "localField": "_character.collection_id", "foreignField": "collection_id", "as": "_collection"}},
        {"$unwind": {"path": "$_collection", "preserveNullAndEmptyArrays": True}},
        {"$project": {"chat_id": 1, "message_id": 1, "character_id": 1, "name": 1, "parts": 1,
                      "character_name": "$_character.name", "collection_id": "$_character.collection_id",
                      "collection_name": "$_collection.name"}},
    ]).to_list(length=1)
    if not rows:
        return None
    row = rows[0]
    drop = {key: row.get(key) for key in ("chat_id", "message_id", "character_id", "name", "parts")}
    character = {"name": row.get("character_name"), "collection_id": row.get("collection_id")}
    collection = {"name": row.get("collection_name")}
    return drop, character, collection


async def _send_character_identity(message: Message, character: dict, distance: int = 0) -> None:
    collection = await collections().find_one(
        {"collection_id": character.get("collection_id")},
        {"name": 1},
    ) if character.get("collection_id") is not None else None
    name = str(character.get("name") or "Unknown card")
    collection_name = str((collection or {}).get("name") or "Unknown collection")
    words = [part for part in name.split() if part]
    partial = words[0] if words else name
    full_cmd = f"/gather {name}"
    partial_cmd = f"/gather {partial}"
    distance_line = f"\nMedia hash distance: <code>{int(distance)}/64</code>" if distance else ""
    text = (
        "<b>✦ GATHER DROP IDENTIFIED</b>\n\n"
        f"Card: <b>{html.escape(name)}</b>\n"
        f"Collection: <b>{html.escape(collection_name)}</b>"
        f"{distance_line}\n\n"
        f"Partial name: <code>{html.escape(partial_cmd)}</code>\n"
        f"Full name: <code>{html.escape(full_cmd)}</code>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Copy partial /gather", copy_text=CopyTextButton(text=partial_cmd))],
        [InlineKeyboardButton(text="Copy full /gather", copy_text=CopyTextButton(text=full_cmd))],
    ])
    await _send(message, text, method="reply", reply_markup=keyboard)


async def _try_media_identity(message: Message, media_message: Message) -> bool:
    """Return True after a confident match or an explicit ambiguity response."""
    fingerprint = await fingerprint_message_media(message.bot, media_message)
    if not fingerprint:
        return False
    matches = await find_character_matches(fingerprint)
    if not matches:
        return False

    best = matches[0]
    second = matches[1] if len(matches) > 1 else None
    if second and int(second["distance"]) <= int(best["distance"]) + 1:
        lines = [
            "<b>✦ MEDIA MATCH NEEDS CONFIRMATION</b>",
            "The image is close to more than one archived card:",
            "",
        ]
        for item in matches[:4]:
            character = item["character"]
            collection = await collections().find_one(
                {"collection_id": character.get("collection_id")}, {"name": 1}
            ) if character.get("collection_id") is not None else None
            lines.append(
                f"• <b>{html.escape(str(character.get('name') or 'Unknown'))}</b>"
                f" · {html.escape(str((collection or {}).get('name') or 'Unknown collection'))}"
                f" · <code>#{int(character.get('character_id') or 0)}</code>"
                f" · <code>{int(item['distance'])}/64</code>"
            )
        await _send(message, "\n".join(lines), method="reply")
        return True

    await _send_character_identity(message, best["character"], int(best["distance"]))
    return True


async def _send_na_result(
    message: Message,
    chat_id: int,
    message_id: int,
    *,
    media_message: Message | None = None,
) -> None:
    if media_message and await _try_media_identity(message, media_message):
        return

    match = await _drop_identity_for_message(chat_id, message_id)
    if not match:
        if media_message:
            await _send(
                message,
                "I couldn't match this media to a fingerprinted Gather card. "
                "The owner may need to run <code>/migdbhash</code> once in the main Gather bot "
                "to index older cards, or the image may be different from the archived artwork.",
                method="reply",
            )
        else:
            await _send(message, "I couldn't match that message to the current Gather drop. Reply to the original spawn or forward its image/media.", method="reply")
        return

    _drop, character, _collection = match
    await _send_character_identity(
        message,
        {
            "name": character.get("name") or _drop.get("name"),
            "collection_id": character.get("collection_id"),
            "character_id": _drop.get("character_id"),
        },
    )


@router.message(Command("na"))
async def na_command(message: Message):
    target = message.reply_to_message
    if target:
        await _send_na_result(
            message,
            message.chat.id,
            target.message_id,
            media_message=target,
        )
        return
    if _message_has_media(message):
        await _send_na_result(message, message.chat.id, message.message_id, media_message=message)
        return
    await _send(message, "Reply to a Gather drop/image with <code>/na</code>, or send an image with <code>/na</code> as its caption.", method="reply")


def _message_has_media(message: Message) -> bool:
    if message.photo or message.video or message.animation:
        return True
    document = message.document
    mime_type = str(getattr(document, "mime_type", "") or "").lower() if document else ""
    return mime_type.startswith("image/") or mime_type.startswith("video/")


@router.message(F.caption.regexp(re.compile(r"(?i)^/na(?:@\w+)?(?:\s.*)?$")))
async def na_caption_command(message: Message):
    await _send_na_result(message, message.chat.id, message.message_id, media_message=message)


@router.message(F.forward_origin)
async def forwarded_drop_identifier(message: Message):
    if message.chat.type != "private":
        return
    origin = getattr(message, "forward_origin", None)
    source_chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)
    source_chat_id = getattr(source_chat, "id", None)
    source_message_id = getattr(origin, "message_id", None)
    # Compatibility with Bot API's legacy forward fields when Telegram includes them.
    if source_chat_id is None:
        source_chat_id = getattr(getattr(message, "forward_from_chat", None), "id", None)
    if source_message_id is None:
        source_message_id = getattr(message, "forward_from_message_id", None)
    if source_chat_id is None or source_message_id is None:
        if _message_has_media(message) and await _try_media_identity(message, message):
            return
        await _send(message, "This forwarded media could not be matched. The original message ID is hidden and no matching archived fingerprint was found.", method="reply")
        return
    await _send_na_result(
        message,
        int(source_chat_id),
        int(source_message_id),
        media_message=message if _message_has_media(message) else None,
    )
