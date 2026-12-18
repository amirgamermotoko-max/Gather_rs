from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def today_utc() -> str:
    return utcnow().date().isoformat()


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def fmt_stamp(value: datetime | None) -> str:
    moment = as_utc(value)
    if not moment:
        return "—"
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def fmt_remaining(seconds: float) -> str:
    remaining = max(0, int(seconds))
    days, rest = divmod(remaining, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def ban_is_active(ban: dict | None, now: datetime | None = None) -> bool:
    if not ban:
        return False
    if ban.get("permanent"):
        return True
    until = as_utc(ban.get("until"))
    if until is None:
        return False
    return until > (now or utcnow())


def ban_remaining_text(ban: dict | None, now: datetime | None = None) -> str | None:
    if not ban_is_active(ban, now):
        return None
    if ban.get("permanent"):
        return "permanent"
    until = as_utc(ban.get("until"))
    moment = now or utcnow()
    return fmt_remaining((until - moment).total_seconds())
