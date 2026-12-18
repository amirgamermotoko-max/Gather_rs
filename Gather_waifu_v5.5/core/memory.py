"""وضعیت داغ داخل حافظه. شمارنده دراپ هرگز به دیتابیس نوشته نمی‌شود."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from core.timeutils import ban_is_active, utcnow

# ادمین‌ها: user_id -> سند
admins: dict[int, dict] = {}
# بن فعال: user_id -> سند ban
bans: dict[int, dict] = {}
# فاصله دراپ هر گروه
ratives: dict[int, int] = {}
# شمارنده پیام شمارش‌شونده
counters: dict[int, int] = {}
# رگه آنتی‌اسپم: chat_id -> (user_id, count)
streaks: dict[int, tuple[int | None, int]] = {}
# عنوان آخری که برای گروه دیده‌ایم تا بی‌خودی آپدیت نزنیم
chat_titles: dict[int, str] = {}
# کسی که وسط ویزارد است؛ پیامش شمرده نمی‌شود
wizards: set[tuple[int, int]] = set()
# آخرین Sync نام تلگرام برای جلوگیری از نوشتن دیتابیس در هر پیام
identity_sync: dict[int, float] = {}
# Per-chat/user anti-flood windows: (monotonic timestamp, content fingerprint).
activity_windows: dict[tuple[int, int], deque] = defaultdict(deque)

_chat_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
_user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
# A short writer barrier lets the owner perform a global harem reset without
# racing with card transfers, while normal transfers remain concurrent per user.
harem_reset_condition = asyncio.Condition()
harem_reset_active = False
harem_reset_generation = 0
active_harem_writers = 0
_gather_hits: dict[int, float] = {}

started_monotonic = time.monotonic()
background_tasks: set[asyncio.Task] = set()


def chat_lock(chat_id: int) -> asyncio.Lock:
    return _chat_locks[chat_id]


def user_lock(user_id: int) -> asyncio.Lock:
    return _user_locks[user_id]


def remember_admin(doc: dict) -> None:
    admins[int(doc["user_id"])] = doc


def forget_admin(user_id: int) -> None:
    admins.pop(int(user_id), None)


def remember_ban(user_id: int, ban: dict | None) -> None:
    if ban and ban_is_active(ban):
        bans[int(user_id)] = ban
    else:
        bans.pop(int(user_id), None)


def antispam_rate_hit(
    chat_id: int,
    user_id: int,
    fingerprint: str,
    *,
    burst_count: int,
    burst_window: float,
    duplicate_count: int,
    duplicate_window: float,
) -> str | None:
    """Detect high-rate and repeated-content floods; return a reason when hit."""
    now = time.monotonic()
    key = (int(chat_id), int(user_id))
    bucket = activity_windows[key]
    max_window = max(float(burst_window), float(duplicate_window))
    while bucket and now - bucket[0][0] > max_window:
        bucket.popleft()
    bucket.append((now, str(fingerprint or "")))
    recent_burst = [item for item in bucket if now - item[0] <= float(burst_window)]
    if len(recent_burst) >= max(2, int(burst_count)):
        bucket.clear()
        return "Anti-spam: message burst flood"
    recent_duplicates = [
        item for item in bucket
        if now - item[0] <= float(duplicate_window) and item[1] and item[1] == str(fingerprint or "")
    ]
    if len(recent_duplicates) >= max(2, int(duplicate_count)):
        bucket.clear()
        return "Anti-spam: repeated messages"
    if len(activity_windows) > 30000:
        cutoff = now - max_window * 3
        for old_key, old_bucket in list(activity_windows.items()):
            while old_bucket and now - old_bucket[0][0] > max_window:
                old_bucket.popleft()
            if not old_bucket or old_bucket[-1][0] < cutoff:
                activity_windows.pop(old_key, None)
    return None


def throttle(user_id: int, gap: float = 0.35) -> bool:
    """True یعنی خیلی سریع زده و باید نادیده گرفته شود."""
    now = time.monotonic()
    previous = _gather_hits.get(user_id, 0.0)
    if now - previous < gap:
        return True
    _gather_hits[user_id] = now
    return False


def gc_bans() -> None:
    now = utcnow()
    stale = [uid for uid, ban in bans.items() if not ban_is_active(ban, now)]
    for uid in stale:
        bans.pop(uid, None)


def track(task: asyncio.Task) -> None:
    background_tasks.add(task)
    task.add_done_callback(background_tasks.discard)


async def warmup() -> None:
    import config
    from core.db import db

    admins.clear()
    bans.clear()
    ratives.clear()
    async for doc in db.admins.find():
        remember_admin(doc)
    async for doc in db.users.find({"ban": {"$ne": None}}, {"user_id": 1, "ban": 1}):
        remember_ban(doc["user_id"], doc.get("ban"))
    async for doc in db.chats.find({}, {"chat_id": 1, "rative": 1, "title": 1}):
        chat_id = int(doc["chat_id"])
        ratives[chat_id] = int(doc.get("rative") or config.DEFAULT_RATIVE)
        if doc.get("title"):
            chat_titles[chat_id] = doc["title"]
