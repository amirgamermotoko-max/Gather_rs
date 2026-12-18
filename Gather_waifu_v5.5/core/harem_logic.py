"""چیدمان هارم: recent، اسم کالکشن، ریریتی، کاراکتر خاص."""

from __future__ import annotations

import html
from collections import Counter

from core.rules import name_filter_match, paginate


def aggregate_owned(harem: list[int]) -> dict[int, dict]:
    counts: Counter[int] = Counter(harem or [])
    last: dict[int, int] = {}
    for index, character_id in enumerate(harem or []):
        last[character_id] = index
    return {cid: {"count": count, "last": last[cid]} for cid, count in counts.items()}


def build_groups(
    items: list[dict],
    mode: str,
    rarity_allow: list[int] | None,
    query: str | None,
) -> list[dict]:
    """
    هر item باید این کلیدها را داشته باشد:
    character_id, name, name_lower, parts, collection_id, collection_name,
    rarity_id, count, last
    """
    data = list(items)
    if mode == "character":
        data = [
            item
            for item in data
            if name_filter_match(item["name"], item.get("parts") or [], query or "")
        ]
    elif mode == "rarity":
        allow = set(rarity_allow or [])
        data = [item for item in data if item["rarity_id"] in allow]

    if mode in {"recent", "character"}:
        data.sort(key=lambda item: (-item["last"], item["character_id"]))
        return _group_recent(data)

    data.sort(
        key=lambda item: (
            item["collection_name"].lower(),
            item["collection_id"],
            item["name_lower"],
            item["character_id"],
        )
    )
    return _group_alpha(data)


def _group_recent(newest_first: list[dict]) -> list[dict]:
    groups: list[dict] = []
    index: dict[int, dict] = {}
    for item in newest_first:
        key = item["collection_id"]
        group = index.get(key)
        if group is None:
            group = {
                "collection_id": key,
                "collection_name": item["collection_name"],
                "chars": [],
            }
            index[key] = group
            groups.append(group)
        group["chars"].append(item)
    return groups


def _group_alpha(sorted_items: list[dict]) -> list[dict]:
    groups: list[dict] = []
    current_id = None
    for item in sorted_items:
        if item["collection_id"] != current_id:
            current_id = item["collection_id"]
            groups.append(
                {
                    "collection_id": current_id,
                    "collection_name": item["collection_name"],
                    "chars": [],
                }
            )
        groups[-1]["chars"].append(item)
    return groups


def format_char_line(item: dict) -> str:
    event = f" {item['event_badge']}" if item.get("event_badge") else ""
    rarity = item.get("rarity_badge") or ""
    name = html.escape(item["name"])
    count = f" ×{item['count']}" if int(item.get("count") or 0) > 1 else ""
    return f"<code>{item['character_id']}</code> | {rarity} | {name}{event} |{count}"


def pages_from_groups(
    groups: list[dict],
    totals: dict[int, int],
    limit: int = 860,
    owned: dict[int, int] | None = None,
) -> list[str]:
    pages: list[str] = []
    current: list[str] = []
    size = 0

    def flush() -> None:
        nonlocal current, size
        if current:
            pages.append("\n".join(current))
        current = []
        size = 0

    for group in groups:
        owned_count = (owned or {}).get(group["collection_id"], len(group["chars"]))
        total = totals.get(group["collection_id"], owned_count)
        name = html.escape(group["collection_name"])
        header = f"🎌 <b>{name}</b>  <i>({owned_count}/{total})</i>"
        if current:
            separator = "──────────────"
            if size + len(separator) + len(header) + 2 > limit:
                flush()
            else:
                current.append(separator)
                size += len(separator) + 1
        lines = [format_char_line(item) for item in group["chars"]]
        index = 0
        continued = False
        while index < len(lines):
            piece = header if not continued else header + "  ·  <i>cont.</i>"
            if current and size + len(piece) + 1 > limit:
                flush()
            current.append(piece)
            size += len(piece) + 1
            while index < len(lines):
                line = lines[index]
                if current and size + len(line) + 1 > limit and len(current) > 1:
                    break
                current.append(line)
                size += len(line) + 1
                index += 1
                if size > limit:
                    break
            if index < len(lines):
                flush()
                continued = True
    flush()
    return pages


def page_window(items: list, page: int, per_page: int):
    return paginate(items, page, per_page)
