"""Safe harem escrow operations against Game Bot V4.2's shared users schema.

The card's character_id is the only card data stored in Nova listings. Every
write is confined to users.harem, users.nova_locked_cards and users.nova.card_ops.
No full user document replacement is ever performed.
"""
from __future__ import annotations
from datetime import datetime, timezone
from nova.core.db import users, characters


def _positive_length_slice(array_expr, start_expr, length_expr) -> dict:
    """Build an aggregation slice that never evaluates a zero-length slice."""
    return {
        "$cond": [
            {"$gt": [length_expr, 0]},
            {"$slice": [array_expr, start_expr, length_expr]},
            [],
        ]
    }


async def lock_card(user_id: int, character_id: int, listing_id: str) -> bool:
    existing = await users().find_one({"user_id": int(user_id), "nova_locked_cards.listing_id": listing_id}, {"_id": 1})
    if existing:
        return True
    now = datetime.now(timezone.utc)
    current_harem = {"$ifNull": ["$harem", []]}
    index = {"$indexOfArray": [current_harem, int(character_id)]}
    # Aggregation $slice with three arguments requires a strictly positive
    # length. Guard both sides because a first/last-position card legitimately
    # produces a zero-length prefix/suffix.
    prefix_length = "$$idx"
    suffix_start = {"$add": ["$$idx", 1]}
    suffix_length = {"$subtract": [{"$size": "$$arr"}, suffix_start]}
    new_harem = {"$let": {"vars": {"arr": current_harem, "idx": index}, "in": {
        "$concatArrays": [
            _positive_length_slice("$$arr", 0, prefix_length),
            _positive_length_slice("$$arr", suffix_start, suffix_length),
        ]
    }}}
    result = await users().update_one(
        {"user_id": int(user_id), "harem": int(character_id), "nova_locked_cards.listing_id": {"$ne": listing_id}},
        [{"$set": {
            "harem": new_harem,
            "nova_locked_cards": {"$concatArrays": [{"$ifNull": ["$nova_locked_cards", []]}, [{"listing_id": listing_id, "character_id": int(character_id), "locked_at": now}]]},
        }}],
    )
    if result.modified_count == 1:
        return True
    existing = await users().find_one({"user_id": int(user_id), "nova_locked_cards.listing_id": listing_id}, {"_id": 1})
    return bool(existing)

async def restore_card(user_id: int, character_id: int, listing_id: str) -> bool:
    """Return exactly one escrowed copy; safe to retry after a process crash."""
    marker = f"restore:{listing_id}"
    result = await users().update_one(
        {"user_id": int(user_id), "nova_locked_cards.listing_id": listing_id, "nova.card_ops": {"$ne": marker}},
        [{"$set": {
            "harem": {"$concatArrays": [{"$ifNull": ["$harem", []]}, [int(character_id)]]},
            "nova_locked_cards": {"$filter": {"input": {"$ifNull": ["$nova_locked_cards", []]}, "as": "item", "cond": {"$ne": ["$$item.listing_id", listing_id]}}},
            "nova.card_ops": {"$slice": [{"$concatArrays": [{"$ifNull": ["$nova.card_ops", []]}, [marker]]}, -5000]},
        }}],
    )
    if result.modified_count == 1:
        return True
    return bool(await users().find_one({"user_id": int(user_id), "nova.card_ops": marker}, {"_id": 1}))

async def has_locked_card(seller_id: int, listing_id: str) -> bool:
    """True while the card is escrowed or this listing's seller-side transfer already ran."""
    return bool(await users().find_one({
        "user_id": int(seller_id),
        "$or": [
            {"nova_locked_cards.listing_id": listing_id},
            {"nova.card_ops": f"transfer:seller:{listing_id}"},
        ],
    }, {"_id": 1}))


async def transfer_locked_card(seller_id: int, buyer_id: int, character_id: int, listing_id: str) -> bool:
    """Idempotent two-document saga; caller persists/retries its pending operation."""
    if int(seller_id) == int(buyer_id):
        raise ValueError("Seller cannot buy their own listing")
    seller_marker = f"transfer:seller:{listing_id}"
    buyer_marker = f"transfer:buyer:{listing_id}"
    # Remove escrow only once. If this completes and the process crashes, the
    # buyer-side marker below is still applied by operation recovery.
    seller_result = await users().update_one(
        {"user_id": int(seller_id), "nova_locked_cards.listing_id": listing_id, "nova.card_ops": {"$ne": seller_marker}},
        [{"$set": {
            "nova_locked_cards": {"$filter": {"input": {"$ifNull": ["$nova_locked_cards", []]}, "as": "item", "cond": {"$ne": ["$$item.listing_id", listing_id]}}},
            "nova.card_ops": {"$slice": [{"$concatArrays": [{"$ifNull": ["$nova.card_ops", []]}, [seller_marker]]}, -5000]},
        }}],
    )
    if seller_result.modified_count != 1:
        seller_done = await users().find_one({"user_id": int(seller_id), "nova.card_ops": seller_marker}, {"_id": 1})
        if not seller_done:
            raise RuntimeError("Card escrow is missing; settlement paused for reconciliation")
    # Append the character to buyer harem only once.
    await users().update_one(
        {"user_id": int(buyer_id), "nova.card_ops": {"$ne": buyer_marker}},
        [{"$set": {
            "harem": {"$concatArrays": [{"$ifNull": ["$harem", []]}, [int(character_id)]]},
            "nova.card_ops": {"$slice": [{"$concatArrays": [{"$ifNull": ["$nova.card_ops", []]}, [buyer_marker]]}, -5000]},
        }}],
    )
    return bool(await users().find_one({"user_id": int(buyer_id), "nova.card_ops": buyer_marker}, {"_id": 1}))

async def card_owned_by(user_id: int, character_id: int) -> bool:
    return bool(await users().find_one({"user_id": int(user_id), "harem": int(character_id)}, {"_id": 1}))

async def get_card(character_id: int) -> dict | None:
    return await characters().find_one({"character_id": int(character_id)}, {"_id": 0, "character_id": 1, "name": 1, "collection_id": 1, "rarity_id": 1, "event_id": 1, "total_gathers": 1, "thumbnail_path": 1, "created_at": 1})

async def card_view(character_id: int) -> dict:
    card = await get_card(character_id)
    if not card:
        raise ValueError("Card no longer exists in the Game Bot catalogue")
    rarity = await __import__("nova.core.db", fromlist=["rarities"]).rarities().find_one({"rarity_id": card.get("rarity_id")}, {"_id": 0, "name": 1, "emoji": 1, "order": 1, "price_brackets": 1})
    price_range = None
    if rarity:
        gathers = int(card.get("total_gathers") or 0)
        for bracket in rarity.get("price_brackets") or []:
            low_g = int(bracket.get("gmin", 0) or 0)
            high_g = bracket.get("gmax")
            if gathers >= low_g and (high_g is None or gathers <= int(high_g)):
                price_range = {"min": bracket.get("pmin"), "max": bracket.get("pmax")}
                break
    return {**card, "rarity": rarity or {}, "price_range": price_range}
