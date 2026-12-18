"""کارت‌ها: ساخت، سرچ، چک، و متن آرشیو."""

from __future__ import annotations

import logging
import re

from pymongo.errors import DuplicateKeyError

from core.catalog import catalog, match_catalog, shift_collection_count, shift_rarity_count
from core.db import bump_seq_at_least, db, next_seq
from core.formatting import character_sheet, clip, panel_title, price_line, short_card, user_profile_link
from core.fingerprint import HASH_ALGORITHM, HASH_VERSION, fingerprint_character_media, fingerprint_telegram_media
from core.media import archive_card
from core.thumbnails import delete_thumbnail, generate_thumbnail
from core.rules import name_parts, norm_name
from core.timeutils import utcnow

log = logging.getLogger("bot.cards")


def decorate(character: dict) -> dict:
    view = dict(character)
    collection = catalog.collections.get(character.get("collection_id"))
    rarity = catalog.rarities.get(character.get("rarity_id"))
    event = catalog.events.get(character.get("event_id")) if character.get("event_id") else None
    view["collection_name"] = collection["name"] if collection else "Unknown"
    view["rarity"] = rarity
    view["event"] = event
    view["parts"] = character.get("parts") or name_parts(character.get("name") or "")
    view["name_lower"] = character.get("name_lower") or norm_name(character.get("name") or "")
    return view


def search_filter(text: str) -> dict:
    query = (text or "").strip()
    clauses = [{"name_lower": {"$regex": re.escape(query.lower())}}]
    rarities, events, collections = match_catalog(query)
    if rarities:
        clauses.append({"rarity_id": {"$in": rarities}})
    if events:
        clauses.append({"event_id": {"$in": events}})
    if collections:
        clauses.append({"collection_id": {"$in": collections}})
    return {"$or": clauses}


async def count_search(text: str) -> int:
    if not (text or "").strip():
        return await db.characters.count_documents({})
    return await db.characters.count_documents(search_filter(text))


async def find_one(character_id: int) -> dict | None:
    doc = await db.characters.find_one({"character_id": int(character_id)})
    return decorate(doc) if doc else None


async def search_by_name(text: str, limit: int = 8) -> list[dict]:
    cursor = db.characters.find(search_filter(text)).sort("character_id", 1).limit(limit)
    return [decorate(doc) async for doc in cursor]


async def top_holders(character_id: int, limit: int = 10, bot=None) -> list[dict]:
    pipeline = [
        {"$match": {"harem": int(character_id)}},
        {
            "$project": {
                "user_id": 1,
                "first_name": 1,
                "last_name": 1,
                "display_name": 1,
                "username": 1,
                "count": {
                    "$size": {
                        "$filter": {
                            "input": "$harem",
                            "as": "card",
                            "cond": {"$eq": ["$$card", int(character_id)]},
                        }
                    }
                },
            }
        },
        {"$sort": {"count": -1, "user_id": 1}},
        {"$limit": limit},
    ]
    holders = await db.users.aggregate(pipeline).to_list(limit)

    # Refresh holder identities when their profile has not been synced
    # recently. Calls are limited to this small result set and throttled per user.
    if bot is not None:
        import time

        from core.users import sync_user_identity
        from core import memory

        now_mono = time.monotonic()
        for holder in holders:
            user_id = int(holder["user_id"])
            if now_mono - memory.identity_sync.get(user_id, 0.0) < 45:
                continue
            try:
                telegram_user = await bot.get_chat(user_id)
            except Exception:
                # The Bot API cannot resolve every user (for example, a user
                # who has never opened the bot); keep the name unlinked.
                memory.identity_sync[user_id] = now_mono
                if len(memory.identity_sync) > 20000:
                    cutoff = now_mono - 3600
                    for cached_id, stamped_at in list(memory.identity_sync.items()):
                        if stamped_at < cutoff:
                            memory.identity_sync.pop(cached_id, None)
                    if len(memory.identity_sync) > 20000:
                        memory.identity_sync.clear()
                continue
            await sync_user_identity(telegram_user, force=True)
            holder["username"] = getattr(telegram_user, "username", None)
            first_name = getattr(telegram_user, "first_name", None) or holder.get("first_name")
            last_name = getattr(telegram_user, "last_name", None)
            if first_name:
                holder["first_name"] = first_name
            if last_name:
                holder["last_name"] = last_name
            if first_name or last_name:
                holder["display_name"] = " ".join(
                    part for part in (first_name or "", last_name or "") if part
                ).strip()
    return holders


async def check_text(character_id: int, with_holders: bool = True, bot=None) -> str | None:
    view = await find_one(character_id)
    if not view:
        return None
    if not with_holders:
        return short_card(view, view["collection_name"], view.get("rarity"), view.get("event"))
    lines = [
        character_sheet(view, view["collection_name"], view.get("rarity"), view.get("event")),
        price_line(view.get("rarity"), int(view.get("total_gathers") or 0)),
        f"├─ 📦 <b>Copies in harems:</b> {int(view.get('total_gathers') or 0):,}",
        "",
        panel_title("TOP HOLDERS", "🏆"),
    ]
    holders = await top_holders(character_id, bot=bot)
    if not holders:
        lines.append("╰─ <i>Nobody owns this card yet.</i>")
    else:
        for index, holder in enumerate(holders, start=1):
            lines.append(
                f"{index}. {user_profile_link(holder['user_id'], holder.get('display_name') or ' '.join(part for part in (holder.get('first_name') or '', holder.get('last_name') or '') if part) or None, holder.get('username'))}"
                f"  ·  <code>{holder['user_id']}</code>  <b>×{holder['count']}</b>"
            )
    return clip("\n".join(lines), 1000)


async def preview_next_id() -> tuple[list[int], int]:
    ids = await db.characters.distinct("character_id")
    have = {int(item) for item in ids}
    counter = await db.counters.find_one({"_id": "character"})
    seq = int(counter["seq"]) if counter and counter.get("seq") else 0
    maximum = max(have) if have else 0
    candidate = max(seq + 1, maximum + 1)
    while candidate in have:
        candidate += 1
    gaps = []
    if have:
        for number in range(1, max(have) + 1):
            if number not in have:
                gaps.append(number)
                if len(gaps) >= 6:
                    break
    return gaps, candidate


async def insert_character(
    bot,
    *,
    character_id: int | None,
    file_id: str,
    file_type: str,
    name: str,
    collection: dict,
    rarity: dict,
    event: dict | None,
    uploader_id: int,
    uploader: str,
    thumbnail_source_file_id: str | None = None,
    artist_id: int | None = None,
    artist_name: str | None = None,
) -> dict:
    if character_id is None:
        for _ in range(15):
            character_id = await next_seq("character")
            if not await db.characters.find_one({"character_id": character_id}, {"_id": 1}):
                break
        else:
            raise RuntimeError("Could not allocate a character id.")
    else:
        character_id = int(character_id)
        await bump_seq_at_least("character", character_id)
    archived = await archive_card(
        bot,
        file_id=file_id,
        file_type=file_type,
        character_id=character_id,
        name=name,
        collection=collection["name"],
        rarity=rarity,
        event=event,
        uploader_id=uploader_id,
        uploader=uploader,
        updated=False,
        artist_id=artist_id,
        artist_name=artist_name,
    )
    now = utcnow()
    doc = {
        "character_id": character_id,
        "name": name,
        "name_lower": norm_name(name),
        "parts": name_parts(name),
        "collection_id": collection["collection_id"],
        "rarity_id": rarity["rarity_id"],
        "event_id": event["event_id"] if event else None,
        "file_type": archived["file_type"],
        "file_id": archived["file_id"],
        "db_message_id": archived["db_message_id"],
        "backup_message_id": archived["backup_message_id"],
        "thumbnail_path": None,
        "total_gathers": 0,
        "uploader_id": uploader_id,
        "uploader_name": uploader,
        "artist_id": int(artist_id) if artist_id is not None else None,
        "artist_name": artist_name or None,
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db.characters.insert_one(doc)
    except DuplicateKeyError:
        raise
    # Generate only after the unique card record exists. This prevents a rare
    # concurrent ID collision from overwriting another card's thumbnail.
    thumbnail_path = await generate_thumbnail(
        bot,
        character_id=character_id,
        file_id=archived["file_id"],
        file_type=archived["file_type"],
        thumbnail_source_file_id=thumbnail_source_file_id,
    )
    if thumbnail_path:
        doc["thumbnail_path"] = thumbnail_path
    # Hashing is auxiliary: a Telegram download/decoder failure must not undo
    # an otherwise successful card upload. Nova hashes the same source media.
    fingerprint = None
    try:
        fingerprint = await fingerprint_telegram_media(
            bot,
            file_id=archived["file_id"],
            file_type=archived["file_type"],
            thumbnail_source_file_id=thumbnail_source_file_id,
        )
        if not fingerprint:
            fingerprint = await fingerprint_character_media(
                bot,
                {**doc, "thumbnail_path": thumbnail_path},
            )
    except Exception:
        log.exception("Could not fingerprint new card #%s", character_id)
    fingerprint_fields = {}
    if fingerprint:
        fingerprint_fields = {
            "media_hash": fingerprint,
            "media_hash_algo": HASH_ALGORITHM,
            "media_hash_version": HASH_VERSION,
            "media_hash_updated_at": utcnow(),
        }
        doc.update(fingerprint_fields)
    try:
        metadata_update = {}
        if thumbnail_path:
            metadata_update["thumbnail_path"] = thumbnail_path
        metadata_update.update(fingerprint_fields)
        if metadata_update:
            await db.characters.update_one(
                {"character_id": character_id},
                {"$set": metadata_update},
            )
    except Exception:
        # Fingerprint/thumbnail metadata is auxiliary; the card remains saved
        # and /migdbhash can safely repair missing fingerprints later.
        log.exception("Could not save media metadata for card #%s", character_id)
    shift_collection_count(collection["collection_id"], 1)
    shift_rarity_count(rarity["rarity_id"], 1)
    return doc


async def rewrite_archive(
    bot,
    character: dict,
    *,
    file_id: str | None = None,
    file_type: str | None = None,
    thumbnail_source_file_id: str | None = None,
) -> dict:
    """هر آپدیت یک پیام تازه در آرشیو می‌سازد و لینک قبلی بازنشسته می‌شود."""
    collection = catalog.collections.get(character["collection_id"])
    rarity = catalog.rarities.get(character["rarity_id"])
    event = catalog.events.get(character["event_id"]) if character.get("event_id") else None
    archived = await archive_card(
        bot,
        file_id=file_id or character["file_id"],
        file_type=file_type or character.get("file_type") or "photo",
        character_id=character["character_id"],
        name=character["name"],
        collection=collection["name"] if collection else "Unknown",
        rarity=rarity,
        event=event,
        uploader_id=character.get("uploader_id") or 0,
        uploader=character.get("uploader_name") or "Unknown",
        updated=True,
        artist_id=character.get("artist_id"),
        artist_name=character.get("artist_name"),
    )
    # Only regenerate when media changed, or opportunistically backfill cards
    # that predate thumbnails. Text/catalog edits keep the current thumbnail.
    if file_id is not None or not character.get("thumbnail_path"):
        archived["thumbnail_path"] = await generate_thumbnail(
            bot,
            character_id=character["character_id"],
            file_id=archived["file_id"],
            file_type=archived["file_type"],
            thumbnail_source_file_id=thumbnail_source_file_id,
        )
        if file_id is not None and not archived["thumbnail_path"]:
            # Never keep showing the previous art after a media replacement
            # whose thumbnail could not be generated.
            delete_thumbnail(character.get("thumbnail_path"))

    fingerprint = None
    try:
        if file_id is not None:
            fingerprint = await fingerprint_telegram_media(
                bot,
                file_id=archived["file_id"],
                file_type=archived["file_type"],
                thumbnail_source_file_id=thumbnail_source_file_id,
            )
            if not fingerprint:
                fingerprint = await fingerprint_character_media(bot, {**character, **archived})
        elif not character.get("media_hash"):
            fingerprint = await fingerprint_character_media(bot, {**character, **archived})
    except Exception:
        log.exception("Could not fingerprint updated card #%s", character["character_id"])

    archived["updated_at"] = utcnow()
    update = {"$set": dict(archived)}
    if fingerprint:
        fingerprint_fields = {
            "media_hash": fingerprint,
            "media_hash_algo": HASH_ALGORITHM,
            "media_hash_version": HASH_VERSION,
            "media_hash_updated_at": utcnow(),
        }
        update["$set"].update(fingerprint_fields)
        character.update(fingerprint_fields)
    elif file_id is not None:
        # A replaced image must never retain the previous image's fingerprint.
        update["$unset"] = {
            "media_hash": "",
            "media_hash_algo": "",
            "media_hash_version": "",
            "media_hash_updated_at": "",
        }
        for key in update["$unset"]:
            character.pop(key, None)
    await db.characters.update_one({"character_id": character["character_id"]}, update)
    character.update(archived)
    return character


async def apply_character_update(
    bot,
    character: dict,
    changes: dict,
    *,
    file_id: str | None = None,
    file_type: str | None = None,
    thumbnail_source_file_id: str | None = None,
) -> dict:
    """فیلدهای کارت را عوض می‌کند و یک پیام تازه در آرشیو می‌سازد."""
    updates: dict = {}
    if "name" in changes:
        updates["name"] = changes["name"]
        updates["name_lower"] = norm_name(changes["name"])
        updates["parts"] = name_parts(changes["name"])
    if "collection_id" in changes and int(changes["collection_id"]) != int(character.get("collection_id") or 0):
        shift_collection_count(character.get("collection_id"), -1)
        shift_collection_count(int(changes["collection_id"]), 1)
        updates["collection_id"] = int(changes["collection_id"])
    if "rarity_id" in changes and int(changes["rarity_id"]) != int(character.get("rarity_id") or 0):
        shift_rarity_count(character.get("rarity_id"), -1)
        shift_rarity_count(int(changes["rarity_id"]), 1)
        updates["rarity_id"] = int(changes["rarity_id"])
    if "event_id" in changes and changes["event_id"] != character.get("event_id"):
        updates["event_id"] = changes["event_id"]
    if "artist_id" in changes:
        artist_id = int(changes["artist_id"]) if changes.get("artist_id") is not None else None
        artist_name = changes.get("artist_name") or None
        if artist_id != character.get("artist_id") or artist_name != character.get("artist_name"):
            updates["artist_id"] = artist_id
            updates["artist_name"] = artist_name
    if updates:
        await db.characters.update_one({"character_id": character["character_id"]}, {"$set": updates})
        character.update(updates)
    if updates or file_id:
        await rewrite_archive(
            bot,
            character,
            file_id=file_id,
            file_type=file_type,
            thumbnail_source_file_id=thumbnail_source_file_id,
        )
    return character


async def owned_items(user: dict) -> list[dict]:
    """آیتم‌های یکتا برای رندر هارم، با last index از آرایه."""
    from core.harem_logic import aggregate_owned
    from core.users import fetch_characters

    harem = list(user.get("harem") or [])
    summary = aggregate_owned(harem)
    chars = await fetch_characters(list(summary))
    items = []
    for character_id, meta in summary.items():
        character = chars.get(character_id)
        if not character:
            continue
        view = decorate(character)
        from core.formatting import badge

        items.append(
            {
                "character_id": character_id,
                "name": view["name"],
                "name_lower": view["name_lower"],
                "parts": view["parts"],
                "collection_id": view["collection_id"],
                "collection_name": view["collection_name"],
                "rarity_id": view["rarity_id"],
                "count": meta["count"],
                "last": meta["last"],
                "rarity_badge": badge(view.get("rarity")),
                "event_badge": badge(view.get("event")) if view.get("event") else "",
                "file_id": view.get("file_id"),
                "file_type": view.get("file_type"),
                "db_message_id": view.get("db_message_id"),
            }
        )
    return items
