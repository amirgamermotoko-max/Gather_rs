"""دسترسی ادمین. کاربر عادی هیچ پاسخی نمی‌گیرد."""

from __future__ import annotations

import config
from core import memory

# کلیدها دقیقاً همان فهرست قابل تیک‌زدن هستند.
PERMISSIONS: list[tuple[str, str]] = [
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
    ("artist", "Artist management"),
    ("event", "event"),
    ("rarity", "rarity"),
    ("collection", "collection"),
    ("tharem", "tharem"),
    ("upanel", "upanel"),
    ("status", "status"),
    ("spamgroups", "spamgroups"),
    ("groupmanagement", "Group Management"),
]

PERM_KEYS = [key for key, _label in PERMISSIONS]


def blank_perms() -> dict[str, bool]:
    return {key: False for key in PERM_KEYS}


def is_owner(user_id: int) -> bool:
    return int(user_id) == int(config.OWNER_ID)


def is_privileged(user_id: int) -> bool:
    return is_owner(user_id) or int(user_id) in memory.admins


def has_perm(user_id: int, perm: str) -> bool:
    if is_owner(user_id):
        return True
    admin = memory.admins.get(int(user_id))
    if not admin:
        return False
    return bool((admin.get("perms") or {}).get(perm))


async def gate(message, perm: str) -> bool:
    user = message.from_user
    if not user:
        return False
    if is_owner(user.id):
        return True
    admin = memory.admins.get(user.id)
    if not admin:
        return False
    if (admin.get("perms") or {}).get(perm):
        return True
    await message.reply(
        "⛔ <b>Access denied.</b>\nThis command isn't in your admin permissions."
    )
    return False


async def owner_gate(message) -> bool:
    user = message.from_user
    if not user:
        return False
    if is_owner(user.id):
        return True
    if user.id in memory.admins:
        await message.reply("⛔ <b>Owner only.</b>\nThis action stays with the bot owner.")
    return False
