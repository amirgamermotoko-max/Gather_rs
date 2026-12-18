"""قوانین خالص بازی. این ماژول هیچ وابستگی به تلگرام یا دیتابیس ندارد."""

from __future__ import annotations

import difflib
import re
from datetime import timedelta


def norm_name(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def name_parts(value: str) -> list[str]:
    raw = re.split(r"\s+", (value or "").strip().lower())
    parts: list[str] = []
    for token in raw:
        token = token.strip(".,!?:;\"'`()[]{}<>~*_/\\|")
        if token:
            parts.append(token)
    return parts


def gather_matches(character_name: str, query: str) -> bool:
    """حداقل یک بخش کامل از اسم کافی است. «yo» برای Yor قبول نیست."""
    query_parts = name_parts(query)
    parts = name_parts(character_name)
    if not query_parts or not parts:
        return False
    if query_parts == parts:
        return True
    return any(part in parts for part in query_parts)


def name_filter_match(name: str, parts: list[str], query: str) -> bool:
    q = norm_name(query)
    if not q:
        return False
    if q == norm_name(name) or q in parts:
        return True
    return len(q) >= 3 and q in norm_name(name)


def countable_text(text: str | None, is_sticker: bool) -> bool:
    if is_sticker:
        return True
    if not text or not text.strip():
        return False
    if text.startswith("/"):
        return False
    return True


def next_streak(previous: tuple[int | None, int], user_id: int) -> tuple[int, int]:
    prev_user, prev_count = previous
    if prev_user == user_id:
        return user_id, prev_count + 1
    return user_id, 1


def antispam_triggered(streak: int, privileged: bool, limit: int) -> bool:
    return streak >= limit and not privileged


_DURATION = re.compile(r"^\s*(\d+)\s*([mhdw])\s*$", re.IGNORECASE)


def parse_duration(text: str) -> timedelta | None:
    match = _DURATION.fullmatch(text or "")
    if not match:
        return None
    amount = int(match.group(1))
    if amount <= 0:
        return None
    unit = match.group(2).lower()
    if unit == "m":
        return timedelta(minutes=amount)
    if unit == "h":
        return timedelta(hours=amount)
    if unit == "d":
        return timedelta(days=amount)
    return timedelta(weeks=amount)


def is_permanent_word(text: str) -> bool:
    return (text or "").strip().lower() in {"permanent", "perma", "perm", "forever"}


def parse_id_list(text: str | None, limit: int = 30) -> list[int] | None:
    if not text or not text.strip():
        return None
    found: list[int] = []
    for piece in text.split():
        if not piece.isdigit():
            return None
        found.append(int(piece))
        if len(found) > limit:
            return None
    return found or None


def parse_upload_meta(text: str) -> tuple[str, str, str, str | None] | None:
    parts = [piece.strip() for piece in (text or "").split("|")]
    if len(parts) not in (3, 4):
        return None
    name, collection, rarity = parts[0], parts[1], parts[2]
    event = parts[3] if len(parts) == 4 and parts[3] else None
    if not name or not collection or not rarity:
        return None
    if len(name) > 80 or len(collection) > 60 or len(rarity) > 40:
        return None
    if event and len(event) > 40:
        return None
    return name, collection, rarity, event


def parse_range(text: str) -> tuple[int, int] | None:
    match = re.fullmatch(r"\s*(\d+)\s*to\s*(\d+|inf|∞)\s*", (text or "").lower())
    if not match:
        return None
    start = int(match.group(1))
    end_raw = match.group(2)
    end = 10**12 if end_raw in {"inf", "∞"} else int(end_raw)
    if start > end:
        return None
    return start, end


def parse_price_brackets(text: str) -> list[dict] | None:
    chunks = [chunk.strip() for chunk in (text or "").split("|") if chunk.strip()]
    if len(chunks) < 2 or len(chunks) % 2 != 0:
        return None
    brackets: list[dict] = []
    for index in range(0, len(chunks), 2):
        gathers = parse_range(chunks[index])
        prices = parse_range(chunks[index + 1])
        if not gathers or not prices:
            return None
        brackets.append(
            {
                "gmin": gathers[0],
                "gmax": gathers[1],
                "pmin": prices[0],
                "pmax": prices[1],
            }
        )
    return brackets


def _price_bracket_for(brackets: list[dict] | None, gathers: int) -> dict | None:
    """Return the configured price tier for this card's current copy count."""
    if not brackets:
        return None
    amount = max(0, int(gathers))
    matched = [bracket for bracket in brackets if int(bracket["gmin"]) <= amount <= int(bracket["gmax"])]
    if matched:
        # اگر مرز دو بازه یکی باشد، بازه‌ای که از عدد بالاتری شروع شده برنده است.
        return max(matched, key=lambda bracket: (int(bracket["gmin"]), -int(bracket["gmax"])))
    if amount > max(int(bracket["gmax"]) for bracket in brackets):
        return max(brackets, key=lambda bracket: int(bracket["gmax"]))
    return None


def price_for(brackets: list[dict] | None, gathers: int) -> tuple[int, int]:
    """Configured minimum/maximum for the selected tier (not an estimate)."""
    bracket = _price_bracket_for(brackets, gathers)
    if bracket is None:
        return 0, 0
    return int(bracket["pmin"]), int(bracket["pmax"])


def estimated_price_for(brackets: list[dict] | None, gathers: int) -> int | None:
    """Estimate within a tier: fewer copies means closer to its upper price.

    Finite tiers are linearly interpolated from pmax at gmin to pmin at gmax.
    An open-ended tier has no meaningful upper gather bound, so its estimate
    uses the configured price midpoint instead of inventing one.
    """
    bracket = _price_bracket_for(brackets, gathers)
    if bracket is None:
        return None

    gmin = int(bracket["gmin"])
    gmax = int(bracket["gmax"])
    pmin = int(bracket["pmin"])
    pmax = int(bracket["pmax"])
    amount = max(0, int(gathers))

    if gmax >= 10**12 or gmax <= gmin:
        return (pmin + pmax) // 2

    # Clamp to the tier boundaries (also covers counts above the final tier).
    position = min(1.0, max(0.0, (amount - gmin) / (gmax - gmin)))
    value = pmax - position * (pmax - pmin)
    return int(value + 0.5)


def format_brackets(brackets: list[dict] | None) -> str:
    if not brackets:
        return "not set"
    bits = []
    for bracket in brackets:
        gmax = "inf" if bracket["gmax"] >= 10**12 else str(bracket["gmax"])
        bits.append(f"{bracket['gmin']} to {gmax} → {bracket['pmin']} to {bracket['pmax']}")
    return " | ".join(bits)


def level_progress(gathers: int) -> tuple[int, int, int]:
    """سطح، پیشرفت داخل سطح، و مقدار لازم برای سطح بعد. بر اساس تعداد gather."""
    level = 1
    remaining = max(0, int(gathers))
    need = 20
    while remaining >= need and level < 200:
        remaining -= need
        level += 1
        need = 20 + (level - 1) * 10
    return level, remaining, need


def level_title(level: int) -> str:
    title = "Wanderer"
    for threshold, name in (
        (5, "Collector"),
        (10, "Archivist"),
        (15, "Curator"),
        (20, "Myth Keeper"),
        (30, "Saint of Cards"),
        (40, "Living Archive"),
        (60, "Atlas"),
    ):
        if level >= threshold:
            title = name
    return title


def progress_bar(have: int, total: int, width: int = 10) -> str:
    if total <= 0 or have <= 0:
        filled = 0
    else:
        filled = round(width * min(have, total) / total)
        if filled == 0:
            filled = 1
        filled = min(width, filled)
    return "▰" * filled + "▱" * (width - filled)


def too_similar(name: str, existing: list[str], threshold: float = 0.9) -> str | None:
    folded = norm_name(name)
    best_name = None
    best_ratio = 0.0
    for candidate in existing:
        other = norm_name(candidate)
        if not other:
            continue
        if other == folded:
            return candidate
        ratio = difflib.SequenceMatcher(None, folded, other).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_name = candidate
    if best_name and best_ratio >= threshold:
        return best_name
    return None


def clean_custom_emoji_id(value: str | None) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    if text.isdigit() and 5 <= len(text) <= 32:
        return text
    return None


def interpret_emoji(text: str | None, custom_emoji_id: str | None) -> tuple[str, str | None]:
    """اموجی عادی، اموجی پرمیوم (با entity) یا custom_emoji_id متنی."""
    custom = clean_custom_emoji_id(custom_emoji_id)
    raw = (text or "").strip()
    if custom:
        fallback = raw.split()[0] if raw and not raw.isdigit() else "✨"
        return (fallback or "✨")[:16], custom
    if raw.isdigit():
        parsed = clean_custom_emoji_id(raw)
        if parsed:
            return "✨", parsed
    if not raw:
        return "✨", None
    return raw.split()[0][:16], None


def paginate(items: list, page: int, per_page: int) -> tuple[list, int, int]:
    per_page = max(1, per_page)
    pages = max(1, (len(items) + per_page - 1) // per_page)
    page = max(0, min(page, pages - 1))
    start = page * per_page
    return items[start : start + per_page], page, pages


def parse_drop_rate(text: str) -> float | None:
    raw = (text or "").strip().replace("%", "").replace(",", ".")
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    if value < 0 or value > 1_000_000:
        return None
    return value


def parse_gather_cap(text: str):
    """سقف gather یک ریریتی. None یعنی نامحدود، 'bad' یعنی ورودی نامعتبر."""
    raw = (text or "").strip().lower()
    if raw in {"none", "unlimited", "inf", "∞", "off", "0"}:
        return None
    if raw.isdigit():
        value = int(raw)
        if 1 <= value <= 1_000_000:
            return value
    return "bad"


def parse_positive_int(text: str, minimum: int = 1, maximum: int = 100_000) -> int | None:
    raw = (text or "").strip()
    if not raw.isdigit():
        return None
    value = int(raw)
    if value < minimum or value > maximum:
        return None
    return value
