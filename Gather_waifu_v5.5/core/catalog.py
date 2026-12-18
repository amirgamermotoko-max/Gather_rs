"""کش کالکشن، ایونت و ریریتی. کوچک‌اند و تقریباً همیشه در حافظه خوانده می‌شوند."""

from __future__ import annotations

import logging

from core.db import db
from core.rules import norm_name, too_similar

log = logging.getLogger("bot.catalog")


class Catalog:
    def __init__(self) -> None:
        self.collections: dict[int, dict] = {}
        self.events: dict[int, dict] = {}
        self.rarities: dict[int, dict] = {}
        self.collection_counts: dict[int, int] = {}
        self.rarity_counts: dict[int, int] = {}


catalog = Catalog()


async def warmup() -> None:
    catalog.collections.clear()
    catalog.events.clear()
    catalog.rarities.clear()
    async for doc in db.collections.find():
        catalog.collections[int(doc["collection_id"])] = doc
    async for doc in db.events.find():
        catalog.events[int(doc["event_id"])] = doc
    async for doc in db.rarities.find():
        catalog.rarities[int(doc["rarity_id"])] = doc
    catalog.collection_counts = {key: 0 for key in catalog.collections}
    catalog.rarity_counts = {key: 0 for key in catalog.rarities}
    pipeline = [
        {
            "$group": {
                "_id": {"c": "$collection_id", "r": "$rarity_id"},
                "n": {"$sum": 1},
            }
        }
    ]
    async for row in db.characters.aggregate(pipeline):
        ident = row["_id"]
        catalog.collection_counts[ident["c"]] = catalog.collection_counts.get(ident["c"], 0) + row["n"]
        catalog.rarity_counts[ident["r"]] = catalog.rarity_counts.get(ident["r"], 0) + row["n"]
    log.info(
        "catalog collections=%s events=%s rarities=%s",
        len(catalog.collections),
        len(catalog.events),
        len(catalog.rarities),
    )


def collections_sorted() -> list[dict]:
    return sorted(catalog.collections.values(), key=lambda doc: doc.get("name_lower") or "")


def events_sorted() -> list[dict]:
    return sorted(catalog.events.values(), key=lambda doc: doc.get("name_lower") or "")


def rarities_sorted() -> list[dict]:
    return sorted(
        catalog.rarities.values(),
        key=lambda doc: (int(doc.get("order") or 9999), int(doc["rarity_id"])),
    )


def collection_name(collection_id: int | None) -> str:
    if collection_id is None:
        return "Unknown"
    doc = catalog.collections.get(int(collection_id))
    return doc["name"] if doc else "Unknown"


def by_name(bucket: dict[int, dict], name: str) -> dict | None:
    folded = norm_name(name)
    for doc in bucket.values():
        if doc.get("name_lower") == folded:
            return doc
    return None


def similar_name(name: str, bucket: dict[int, dict]) -> str | None:
    return too_similar(name, [doc["name"] for doc in bucket.values()])


def shift_collection_count(collection_id: int, delta: int) -> None:
    catalog.collection_counts[collection_id] = max(0, catalog.collection_counts.get(collection_id, 0) + delta)


def shift_rarity_count(rarity_id: int, delta: int) -> None:
    catalog.rarity_counts[rarity_id] = max(0, catalog.rarity_counts.get(rarity_id, 0) + delta)


def locked_event_ids() -> list[int]:
    return [doc["event_id"] for doc in catalog.events.values() if doc.get("drop_locked")]


def match_catalog(query: str) -> tuple[list[int], list[int], list[int]]:
    """ریریتی، ایونت و کالکشن‌هایی که اسم یا اموجی‌شان با سرچ می‌خواند."""
    q = (query or "").strip().lower()
    if not q:
        return [], [], []

    def hit(doc: dict) -> bool:
        if q in (doc.get("name_lower") or ""):
            return True
        emoji = doc.get("emoji") or ""
        if emoji and q == emoji.lower():
            return True
        custom = doc.get("custom_emoji_id")
        return bool(custom and q == str(custom))

    rarities = [doc["rarity_id"] for doc in catalog.rarities.values() if hit(doc)]
    events = [doc["event_id"] for doc in catalog.events.values() if hit(doc)]
    collections = [doc["collection_id"] for doc in catalog.collections.values() if hit(doc)]
    return rarities, events, collections
