"""نوشتن کالکشن، ایونت و ریریتی. کش حافظه همان لحظه به‌روز می‌شود تا دراپ صبر نکند."""

from __future__ import annotations

import re

from pymongo.errors import DuplicateKeyError

from core.catalog import catalog, similar_name
from core.db import db, next_seq
from core.rules import norm_name, too_similar
from core.timeutils import utcnow
from services.maintenance import detach_event


class CatalogError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def clean_name(name: str, limit: int) -> str:
    folded = re.sub(r"\s+", " ", (name or "").strip())
    if not folded or len(folded) > limit:
        raise CatalogError(f"Name must be 1–{limit} characters.")
    return folded


def order_owner(order: int, except_id: int | None = None) -> dict | None:
    for doc in catalog.rarities.values():
        if except_id is not None and int(doc["rarity_id"]) == int(except_id):
            continue
        if int(doc.get("order") or 0) == int(order):
            return doc
    return None


async def create_collection(name: str) -> dict:
    name = clean_name(name, 60)
    hit = similar_name(name, catalog.collections)
    if hit:
        raise CatalogError(f"Too close to “{hit}”.")
    collection_id = await next_seq("collection")
    doc = {
        "collection_id": collection_id,
        "name": name,
        "name_lower": norm_name(name),
        "created_at": utcnow(),
    }
    try:
        await db.collections.insert_one(doc)
    except DuplicateKeyError as exc:
        raise CatalogError("That collection name is already taken.") from exc
    catalog.collections[collection_id] = doc
    catalog.collection_counts.setdefault(collection_id, 0)
    return doc


async def rename_collection(collection_id: int, name: str) -> dict:
    name = clean_name(name, 60)
    current = catalog.collections.get(int(collection_id))
    if not current:
        raise CatalogError("That collection is gone.")
    others = [doc["name"] for doc in catalog.collections.values() if doc["collection_id"] != current["collection_id"]]
    hit = too_similar(name, others)
    if hit:
        raise CatalogError(f"Too close to “{hit}”.")
    current["name"] = name
    current["name_lower"] = norm_name(name)
    try:
        await db.collections.update_one(
            {"collection_id": current["collection_id"]},
            {"$set": {"name": name, "name_lower": current["name_lower"]}},
        )
    except DuplicateKeyError as exc:
        raise CatalogError("That collection name is already taken.") from exc
    return current


async def delete_collection(collection_id: int) -> None:
    collection_id = int(collection_id)
    if collection_id not in catalog.collections:
        raise CatalogError("That collection is gone.")
    used = await db.characters.count_documents({"collection_id": collection_id})
    if used:
        raise CatalogError(f"{used} cards still belong to this collection. Move them first.")
    await db.collections.delete_one({"collection_id": collection_id})
    catalog.collections.pop(collection_id, None)
    catalog.collection_counts.pop(collection_id, None)


async def create_event(name: str, emoji: str, custom_emoji_id: str | None) -> dict:
    name = clean_name(name, 40)
    hit = similar_name(name, catalog.events)
    if hit:
        raise CatalogError(f"Too close to “{hit}”.")
    event_id = await next_seq("event")
    doc = {
        "event_id": event_id,
        "name": name,
        "name_lower": norm_name(name),
        "emoji": emoji or "✨",
        "custom_emoji_id": custom_emoji_id,
        "drop_locked": False,
        "created_at": utcnow(),
    }
    try:
        await db.events.insert_one(doc)
    except DuplicateKeyError as exc:
        raise CatalogError("That event name is already taken.") from exc
    catalog.events[event_id] = doc
    return doc


async def patch_event(event_id: int, **fields) -> dict:
    current = catalog.events.get(int(event_id))
    if not current:
        raise CatalogError("That event is gone.")
    updates = {}
    if "name" in fields:
        name = clean_name(fields["name"], 40)
        others = [doc["name"] for doc in catalog.events.values() if doc["event_id"] != current["event_id"]]
        hit = too_similar(name, others)
        if hit:
            raise CatalogError(f"Too close to “{hit}”.")
        updates["name"] = name
        updates["name_lower"] = norm_name(name)
    if "emoji" in fields:
        updates["emoji"] = fields["emoji"] or "✨"
        updates["custom_emoji_id"] = fields.get("custom_emoji_id")
    if "drop_locked" in fields:
        updates["drop_locked"] = bool(fields["drop_locked"])
    if not updates:
        return current
    try:
        await db.events.update_one({"event_id": current["event_id"]}, {"$set": updates})
    except DuplicateKeyError as exc:
        raise CatalogError("That event name is already taken.") from exc
    current.update(updates)
    return current


async def delete_event(event_id: int) -> int:
    event_id = int(event_id)
    if event_id not in catalog.events:
        raise CatalogError("That event is gone.")
    detached = await detach_event(event_id)
    await db.events.delete_one({"event_id": event_id})
    catalog.events.pop(event_id, None)
    return detached


def _rarity_doc(rarity_id: int, draft: dict, *, created: bool) -> dict:
    name = clean_name(draft.get("name") or "", 40)
    order = draft.get("order")
    if order is None:
        raise CatalogError("Set a rarity order before saving.")
    taken = order_owner(int(order), None if created else rarity_id)
    if taken:
        raise CatalogError(f"Order {int(order)} already belongs to {taken['name']}.")
    hit_bucket = {
        doc["rarity_id"]: doc
        for doc in catalog.rarities.values()
        if created or doc["rarity_id"] != rarity_id
    }
    hit = similar_name(name, hit_bucket)
    if hit:
        raise CatalogError(f"Too close to “{hit}”.")
    limit = draft.get("gather_limit")
    return {
        "rarity_id": int(rarity_id),
        "name": name,
        "name_lower": norm_name(name),
        "emoji": draft.get("emoji") or "✨",
        "custom_emoji_id": draft.get("custom_emoji_id"),
        "drop_rate": float(draft.get("drop_rate") or 0),
        "gather_limit": int(limit) if limit else None,
        "drop_locked": bool(draft.get("drop_locked")),
        "price_brackets": list(draft.get("price_brackets") or []),
        "order": int(order),
    }


async def create_rarity(draft: dict) -> dict:
    rarity_id = await next_seq("rarity")
    doc = _rarity_doc(rarity_id, draft, created=True)
    doc["created_at"] = utcnow()
    try:
        await db.rarities.insert_one(doc)
    except DuplicateKeyError as exc:
        raise CatalogError("That rarity name or id is already taken.") from exc
    catalog.rarities[rarity_id] = doc
    catalog.rarity_counts.setdefault(rarity_id, 0)
    return doc


async def save_rarity(rarity_id: int, draft: dict) -> dict:
    if int(rarity_id) not in catalog.rarities:
        raise CatalogError("That rarity is gone.")
    doc = _rarity_doc(int(rarity_id), draft, created=False)
    doc["created_at"] = catalog.rarities[int(rarity_id)].get("created_at")
    try:
        await db.rarities.update_one({"rarity_id": int(rarity_id)}, {"$set": doc})
    except DuplicateKeyError as exc:
        raise CatalogError("That rarity name is already taken.") from exc
    catalog.rarities[int(rarity_id)] = doc
    return doc


async def delete_rarity(rarity_id: int) -> None:
    rarity_id = int(rarity_id)
    if rarity_id not in catalog.rarities:
        raise CatalogError("That rarity is gone.")
    used = await db.characters.count_documents({"rarity_id": rarity_id})
    if used:
        raise CatalogError(f"{used} cards still use this rarity. Move them first.")
    await db.rarities.delete_one({"rarity_id": rarity_id})
    catalog.rarities.pop(rarity_id, None)
    catalog.rarity_counts.pop(rarity_id, None)
