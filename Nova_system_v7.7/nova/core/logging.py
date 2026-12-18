from __future__ import annotations
import hashlib
import html
import logging
import re
import json
from datetime import timedelta
import httpx
import config
from nova.core.db import admin_logs, log_outbox
from nova.core.time import utcnow
from nova.core.presentation import small_caps_html

log = logging.getLogger("nova.audit")

def esc(value) -> str:
    return html.escape(str(value if value is not None else "—"))

async def _send_telegram(channel_id: int, text: str) -> bool:
    if not channel_id or not config.BOT_TOKEN:
        return False
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage", json={
                "chat_id": channel_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True,
            })
            response.raise_for_status()
            payload = response.json()
            if not payload.get("ok"):
                log.warning("Telegram log rejected: %s", payload)
                return False
            return True
    except Exception:
        log.exception("Failed to send Telegram log")
        return False

async def _deliver(event_id: str, channel_id: int, text: str) -> None:
    if not channel_id or not config.BOT_TOKEN:
        return
    now = utcnow()
    await log_outbox().update_one({"_id": event_id}, {"$setOnInsert": {
        "channel_id": int(channel_id), "text": text, "status": "pending", "created_at": now,
        "expires_at": now + timedelta(days=14),
    }}, upsert=True)
    row = await log_outbox().find_one({"_id": event_id})
    if not row or row.get("status") == "sent":
        return
    if await _send_telegram(int(row["channel_id"]), row["text"]):
        await log_outbox().update_one({"_id": event_id, "status": "pending"}, {"$set": {"status": "sent", "sent_at": utcnow()}})

async def telegram_log(channel_id: int, text: str, event_id: str | None = None) -> None:
    key = event_id or hashlib.sha256(f"{channel_id}|{text}".encode()).hexdigest()
    await _deliver(key, channel_id, text)

def _tag(value: object) -> str:
    slug = re.sub(r"[^A-Za-z0-9_]+", "_", str(value or "").strip()).strip("_").upper()
    return slug[:40]


def _search_tags(namespace: str, category: str, details: dict) -> str:
    category_slug = _tag(category)
    category_parts = [part for part in category_slug.split("_") if part]
    tags = ["#NOVA", f"#NOVA_{namespace}"]
    if category_parts:
        # Add both a broad game/action tag (#MINES) and a precise event tag
        # (#MINES_ROUND_LOST) so Telegram channel search stays convenient.
        tags.extend([f"#{category_parts[0]}", f"#{category_slug}"])
    for key, value in details.items():
        normalized = re.sub(r"[^a-z]", "", str(key).lower())
        if normalized in {
            "player", "user", "userid", "playerid", "from", "to", "buyer", "seller",
            "admin", "owner", "target", "targetuser", "targetuserid", "winner",
        }:
            raw = str(value or "")
            if raw.isdigit():
                tags.append(f"#U{raw}")
        if normalized in {"operation", "operationid", "game", "listing", "auction", "claim"}:
            raw = str(value or "")
            if raw and len(raw) <= 32 and re.fullmatch(r"[A-Za-z0-9_-]+", raw):
                tags.append(f"#ID_{_tag(raw)}")
    return " ".join(dict.fromkeys(tag for tag in tags if tag not in {"#", "#NOVA_"}))


def _display_value(value: object) -> str:
    if isinstance(value, (dict, list, tuple)):
        raw = json.dumps(value, ensure_ascii=False, default=str)
    else:
        raw = str(value if value is not None else "—")
    return html.escape(raw[:900])


def _detail_icon(key: object) -> str:
    name = re.sub(r"[^a-z]", "", str(key).lower())
    icons = {
        "player": "👤", "user": "👤", "from": "📤", "to": "📥", "buyer": "🛒",
        "seller": "💼", "admin": "🛡️", "owner": "👑", "target": "🎯",
        "amount": "💠", "bet": "🎲", "stake": "🎲", "payout": "🏆", "fee": "🧾",
        "netresult": "📊", "result": "✨", "status": "📌", "game": "🎮",
        "operation": "🔖", "wallet": "👛", "address": "📍", "comment": "💬",
        "card": "🃏", "prize": "🎁", "risk": "⚖️", "bombcount": "💣",
    }
    return icons.get(name, "▪️")


def _audit_message(title: str, namespace: str, category: str, details: dict, created_at, event_id: str | None = None) -> str:
    stamp = created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if created_at else "—"
    lines = [
        "✦ <b>ɴᴏᴠᴀ · ᴀᴜᴅɪᴛ ʟᴏɢ</b>",
        f"<b>{html.escape(title)}</b>",
        f"🕒 <code>{stamp}</code>",
        _search_tags(namespace, category, details),
        "━━━━━━━━━━━━━━━━━━",
    ]
    for key, value in details.items():
        label = html.escape(str(key).replace("_", " ").title())
        lines.append(f"{_detail_icon(key)} <b>{label}:</b> {_display_value(value)}")
    if event_id:
        lines.extend(["━━━━━━━━━━━━━━━━━━", f"🆔 <code>{html.escape(str(event_id)[:120])}</code>"])
    # Truncate only between complete lines so Telegram never receives broken
    # HTML entities/tags when a verbose operation exceeds its message limit.
    bounded: list[str] = []
    for line in lines:
        candidate = "\n".join((*bounded, line))
        if len(candidate) > 3900:
            bounded.append("…")
            break
        bounded.append(line)
    return small_caps_html("\n".join(bounded))


async def admin_activity(admin_id: int, action: str, details: dict, *, actor_name: str | None = None, event_id: str | None = None) -> None:
    entry = {
        "admin_id": int(admin_id), "action": action, "details": details,
        "actor_name": actor_name, "created_at": utcnow(),
        "search_tags": _search_tags("ADMIN", action, {**details, "admin": admin_id}).split(),
    }
    if event_id:
        await admin_logs().update_one({"_id": event_id}, {"$setOnInsert": entry}, upsert=True)
        existing = await admin_logs().find_one({"_id": event_id}) or {**entry, "_id": event_id}
    else:
        result = await admin_logs().insert_one(entry)
        existing = {**entry, "_id": result.inserted_id}
    detail_data = dict(details)
    detail_data.setdefault("Admin", int(admin_id))
    if actor_name:
        detail_data.setdefault("Actor", actor_name)
    message = _audit_message("ADMIN ACTIVITY · " + action.replace("_", " ").upper(), "ADMIN", action, detail_data,
                              existing.get("created_at"), str(event_id or existing.get("_id")))
    await _deliver(f"admin:{event_id or existing['_id']}", config.NOVA_ADMIN_LOG_CHANNEL_ID, message)


async def transaction_log(kind: str, details: dict, event_id: str | None = None) -> None:
    stable_id = event_id or str(details.get("Operation") or details.get("operation_id") or hashlib.sha256(f"{kind}|{details}".encode()).hexdigest())
    message = _audit_message("TRANSACTION · " + kind.upper(), "TX", kind, details, utcnow(), stable_id)
    await _deliver(f"transaction:{stable_id}", config.NOVA_TRANSACTION_LOG_CHANNEL_ID, message)

async def flush_log_outbox(limit: int = 50) -> int:
    rows = await log_outbox().find({"status": "pending"}).sort("created_at", 1).limit(limit).to_list(length=limit)
    delivered = 0
    for row in rows:
        if await _send_telegram(int(row["channel_id"]), row["text"]):
            await log_outbox().update_one({"_id": row["_id"], "status": "pending"}, {"$set": {"status": "sent", "sent_at": utcnow()}})
            delivered += 1
    return delivered

async def cleanup_admin_logs() -> int:
    cutoff = utcnow() - timedelta(days=config.ADMIN_LOG_RETENTION_DAYS)
    result = await admin_logs().delete_many({"created_at": {"$lt": cutoff}})
    return int(result.deleted_count)
