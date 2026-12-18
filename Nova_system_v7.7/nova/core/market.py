from __future__ import annotations
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
import re
from pymongo import DESCENDING, ASCENDING
from pymongo.errors import DuplicateKeyError
import config
from nova.core.db import marketplace, auctions, users, characters, wallets_ledger, pending_ops
from nova.core.cards import lock_card, restore_card, transfer_locked_card, has_locked_card, card_view, get_card
from nova.core.money import amount, fmt, fee_for, mongo, dec, subtract_amount
from nova.core.wallet import apply_wallet_delta, change_treasury, add_recent_transaction
from nova.core.operations import begin_idempotent, find_idempotent, update_operation, complete_operation, fail_operation, operation_result, due_pending_filter, defer_operation_retry
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.time import utcnow
from nova.core.logging import transaction_log

async def _process_listing_creation(opid: str) -> dict:
    op = await operation_result(opid)
    if not op:
        raise ValueError("Listing operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"listing_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Listing creation failed")
    p = op.get("payload") or {}
    seller_id, character_id, price = int(p["seller_id"]), int(p["character_id"]), amount(p["price"])
    now = utcnow()
    row = {"_id": opid, "seller_id": seller_id, "character_id": character_id, "price": mongo(price),
           "status": "creating", "created_at": now, "expires_at": now + timedelta(hours=config.MARKETPLACE_TTL_HOURS)}
    await marketplace().update_one({"_id": opid}, {"$setOnInsert": row}, upsert=True)
    listing = await marketplace().find_one({"_id": opid}) or row
    if listing.get("status") == "active":
        result = {"listing_id": opid, "price": str(price), "expires_at": listing["expires_at"].isoformat()}
        await complete_operation(opid, result=result)
        return result
    if listing.get("status") != "creating":
        # A recovery worker may revisit an operation after its listing was
        # cancelled, expired, sold, or marked failed by another recovery pass.
        # Treat terminal states as reconciled instead of raising on every sweep.
        terminal = {"failed", "cancelled", "expired", "sold", "removed"}
        status = str(listing.get("status") or "missing")
        if status in terminal:
            reason = f"Listing is already {status}; activation was not retried"
            await fail_operation(opid, reason)
            return {"listing_id": opid, "status": status, "reconciled": True}
        raise ValueError(f"Listing cannot be activated from status: {status}")
    if not await lock_card(seller_id, character_id, opid):
        await marketplace().update_one({"_id": opid, "status": "creating"}, {"$set": {"status": "failed", "failed_at": utcnow(), "error": "card_not_owned"}})
        await fail_operation(opid, "That card is not available in your harem")
        raise ValueError("That card is not available in your harem")
    await marketplace().update_one({"_id": opid, "status": "creating"}, {"$set": {"status": "active", "activated_at": utcnow()}})
    listing = await marketplace().find_one({"_id": opid}) or row
    result = {"listing_id": opid, "price": str(price), "expires_at": listing["expires_at"].isoformat()}
    await complete_operation(opid, result=result)
    return result

async def create_listing(seller_id: int, character_id: int, price_value, key: str) -> dict:
    seller_id, character_id = int(seller_id), int(character_id)
    await require_active(seller_id)
    price = amount(price_value)
    if price <= 0 or price > amount(config.MAX_LISTING_PRICE):
        raise ValueError("Invalid listing price")
    card = await card_view(character_id)
    settings = await get_settings()
    allowed = {int(x) for x in (settings.get("marketplace_allowed_rarities") or [])}
    character = await characters().find_one({"character_id": character_id}, {"rarity_id": 1}) or {}
    rarity_id = int(character.get("rarity_id", -1))
    if allowed and rarity_id not in allowed:
        raise ValueError("This rarity is not currently allowed in the Marketplace")
    floor = amount((card.get("price_range") or {}).get("min") or 0)
    if price < floor:
        raise ValueError(f"Minimum listing price for this rarity is {fmt(floor)} NOVA")
    opid, _idem, _created = await begin_idempotent(seller_id, key, "marketplace_create", {
        "seller_id": seller_id, "character_id": character_id, "price": str(price),
    })
    return await _process_listing_creation(opid)

async def _purchase_has_financial_effects(opid: str, buyer_id: int, seller_id: int) -> bool:
    """Return true once any wallet effect may have been committed.

    The journal step is checked first, followed by wallet markers to cover the
    crash window between a Mongo wallet update and the journal update.
    """
    op = await operation_result(opid) or {}
    if op.get("step") in {"buyer_debited", "seller_credited", "treasury_credited", "card_transferred"}:
        return True
    buyer_marker = f"{opid}:buyer"
    seller_marker = f"{opid}:seller"
    buyer = await users().find_one({"user_id": buyer_id, "nova.applied_ops": buyer_marker}, {"_id": 1})
    if buyer:
        return True
    seller = await users().find_one({"user_id": seller_id, "nova.applied_ops": seller_marker}, {"_id": 1})
    return bool(seller)


async def _fail_purchase_before_effects(opid: str, listing: dict | None, buyer_id: int, seller_id: int, reason: str, *, listing_state: str = "active") -> None:
    """Fail a purchase only when the buyer/seller/treasury effects have not begun."""
    if await _purchase_has_financial_effects(opid, buyer_id, seller_id):
        raise RuntimeError(
            f"Marketplace purchase {opid} has a recorded financial effect; "
            f"automatic failure was blocked for reconciliation: {reason}"
        )
    if listing and listing.get("status") == "settling" and listing.get("purchase_id") == opid:
        if listing_state == "active":
            await marketplace().update_one(
                {"_id": listing["_id"], "status": "settling", "purchase_id": opid},
                {"$set": {"status": "active"}, "$unset": {"buyer_id": "", "purchase_id": ""}},
            )
        else:
            await marketplace().update_one(
                {"_id": listing["_id"], "status": "settling", "purchase_id": opid},
                {"$set": {"status": listing_state, "failed_at": utcnow(), "error": reason[:300]}},
            )
    await fail_operation(opid, reason)
    raise ValueError(reason)


async def _process_purchase(opid: str) -> dict:
    op = await operation_result(opid)
    if not op:
        raise ValueError("Purchase operation not found")
    if op.get("status") == "complete":
        result = op.get("result") or {}
        return {"operation_id": opid, "status": "complete", **result}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Purchase failed")

    p = op.get("payload") or {}
    listing_id, buyer_id = p["listing_id"], int(p["buyer_id"])
    seller_id, character_id = int(p["seller_id"]), int(p["character_id"])
    price, fee, net = amount(p["price"]), amount(p["fee"]), amount(p["net"])
    listing = await marketplace().find_one({"_id": listing_id})
    if not listing:
        await _fail_purchase_before_effects(
            opid, None, buyer_id, seller_id, "Marketplace listing no longer exists"
        )

    if listing.get("status") == "active":
        claim = await marketplace().update_one(
            {"_id": listing_id, "status": "active", "expires_at": {"$gt": utcnow()}},
            {"$set": {"status": "settling", "buyer_id": buyer_id, "purchase_id": opid}},
        )
        listing = await marketplace().find_one({"_id": listing_id}) or listing

    if listing.get("status") == "sold" and listing.get("purchase_id") == opid:
        result = {"listing_id": listing_id, "price": str(price), "fee": str(fee), "seller_net": str(net)}
        await complete_operation(opid, result=result)
        return {"operation_id": opid, "status": "complete", **result}

    if listing.get("status") != "settling" or listing.get("purchase_id") != opid:
        reason = "Marketplace listing is no longer available"
        if listing.get("status") == "settling":
            reason = "This listing is being purchased by another player"
        await _fail_purchase_before_effects(opid, listing, buyer_id, seller_id, reason)

    # Verify seller escrow before the first wallet effect. If escrow is missing,
    # no money has moved and this purchase can be made terminal safely.
    if not await has_locked_card(seller_id, listing_id):
        await _fail_purchase_before_effects(
            opid, listing, buyer_id, seller_id,
            "Seller card escrow is missing; listing was paused for reconciliation",
            listing_state="failed",
        )

    try:
        await apply_wallet_delta(buyer_id, f"{opid}:buyer", -price, require_available=True)
    except ValueError as exc:
        await _fail_purchase_before_effects(opid, listing, buyer_id, seller_id, str(exc))
    await update_operation(opid, step="buyer_debited")

    # Each financial/card step is marked independently. A later crash replays
    # only missing effects through their stable wallet/escrow operation IDs.
    await apply_wallet_delta(seller_id, f"{opid}:seller", net)
    await update_operation(opid, step="seller_credited")
    if fee:
        await change_treasury(f"{opid}:treasury", fee)
    await update_operation(opid, step="treasury_credited")
    if not await transfer_locked_card(seller_id, buyer_id, character_id, listing_id):
        raise RuntimeError("Card transfer did not complete; purchase remains pending for recovery")
    await update_operation(opid, step="card_transferred")

    finalized = await marketplace().update_one(
        {"_id": listing_id, "status": "settling", "purchase_id": opid},
        {"$set": {
            "status": "sold", "buyer_id": buyer_id, "sold_at": utcnow(),
            "sale_price": mongo(price), "fee": mongo(fee), "seller_net": mongo(net),
        }},
    )
    if finalized.modified_count != 1:
        latest = await marketplace().find_one({"_id": listing_id}) or {}
        if latest.get("status") != "sold" or latest.get("purchase_id") != opid:
            raise RuntimeError("Marketplace settlement effects are recorded but listing finalization needs recovery")

    now = utcnow()
    await add_recent_transaction(buyer_id, {"id": opid, "type": "market_buy", "amount": str(price), "peer_id": seller_id, "character_id": character_id, "at": now}, f"recent:{opid}:buyer")
    await add_recent_transaction(seller_id, {"id": opid, "type": "market_sale", "amount": str(net), "fee": str(fee), "peer_id": buyer_id, "character_id": character_id, "at": now}, f"recent:{opid}:seller")
    try:
        await wallets_ledger().update_one({"_id": opid}, {"$setOnInsert": {"kind": "marketplace", "from_id": buyer_id, "to_id": seller_id, "amount": mongo(price), "fee": mongo(fee), "created_at": now, "expire_at": now + timedelta(days=14)}}, upsert=True)
    except Exception:
        pass
    await transaction_log("Marketplace sale", {"Operation": opid, "Listing": listing_id, "Buyer": buyer_id, "Seller": seller_id, "Card": f"#{character_id}", "Price": fmt(price), "Fee": fmt(fee), "Seller received": fmt(net)}, event_id=opid)
    result = {"listing_id": listing_id, "price": str(price), "fee": str(fee), "seller_net": str(net)}
    await complete_operation(opid, result=result)
    return {"operation_id": opid, "status": "complete", **result}

async def buy_listing(buyer_id: int, listing_id: str, key: str) -> dict:
    buyer_id = int(buyer_id)
    existing = await find_idempotent(buyer_id, key, "marketplace_buy")
    if existing:
        p = existing.get("payload") or {}
        if p.get("listing_id") != listing_id:
            raise ValueError("This idempotency key has already been used for a different purchase")
        op = await operation_result(existing["operation_id"])
        if op and op.get("status") == "complete":
            return {"operation_id": existing["operation_id"], "status": "complete", "duplicate": True, **(op.get("result") or {})}
        if op and op.get("status") == "failed":
            raise ValueError(op.get("error") or "Purchase failed")
        return await _process_purchase(existing["operation_id"])
    await require_active(buyer_id)
    listing = await marketplace().find_one({"_id": listing_id, "status": "active", "expires_at": {"$gt": utcnow()}})
    if not listing:
        raise ValueError("This marketplace listing is no longer available")
    seller_id = int(listing["seller_id"])
    if seller_id == buyer_id:
        raise ValueError("You cannot buy your own listing")
    price = dec(listing["price"])
    settings = await get_settings()
    fee = fee_for(price, settings["marketplace_fee_percent"], settings["marketplace_fee_cap"])
    net = subtract_amount(price, fee)
    if net < 0:
        raise ValueError("Marketplace fee exceeds the sale price")
    opid, _row, created = await begin_idempotent(buyer_id, key, "marketplace_buy", {
        "listing_id": listing_id, "buyer_id": buyer_id, "seller_id": seller_id, "character_id": int(listing["character_id"]),
        "price": str(price), "fee": str(fee), "net": str(net),
    })
    op = await operation_result(opid)
    if not created and op and op.get("status") == "complete":
        return {"operation_id": opid, "status": "complete", "duplicate": True, **(op.get("result") or {})}
    if op and op.get("status") == "failed":
        raise ValueError(op.get("error") or "Purchase failed")
    try:
        return await _process_purchase(opid)
    except ValueError as exc:
        op = await operation_result(opid)
        if not op or not op.get("step"):
            await marketplace().update_one({"_id": listing_id, "status": "settling", "purchase_id": opid}, {"$set": {"status": "active"}, "$unset": {"buyer_id": "", "purchase_id": ""}})
            await fail_operation(opid, str(exc))
        raise

async def cancel_listing(user_id: int, listing_id: str) -> dict:
    listing = await marketplace().find_one({"_id": listing_id, "seller_id": int(user_id), "status": {"$in": ["active", "cancelling"]}})
    if not listing:
        raise ValueError("Active listing not found")
    if listing.get("status") != "cancelling":
        claimed = await marketplace().update_one({"_id": listing_id, "seller_id": int(user_id), "status": "active"}, {"$set": {"status": "cancelling", "cancelled_by": int(user_id), "cancelled_at": utcnow()}})
        if claimed.modified_count != 1:
            raise ValueError("This listing is already being purchased or has expired")
    await restore_card(int(user_id), int(listing["character_id"]), listing_id)
    await marketplace().update_one({"_id": listing_id, "status": "cancelling"}, {"$set": {"status": "cancelled", "finished_at": utcnow()}})
    return {"listing_id": listing_id, "status": "cancelled"}

async def get_my_listings(user_id: int, status: str = "active") -> list[dict]:
    rows = await marketplace().find({"seller_id": int(user_id), "status": status}).sort("created_at", DESCENDING).limit(100).to_list(length=100)
    return [await enrich_listing(x) for x in rows]

async def card_market_stats(
    character_id: int,
    *,
    exclude_listing_id: str | None = None,
    exclude_auction_id: str | None = None,
) -> dict:
    cid = int(character_id)
    now = utcnow()
    market_rows = await marketplace().find(
        {"character_id": cid, "status": "active", "expires_at": {"$gt": now}},
        {"_id": 1, "price": 1},
    ).to_list(length=500)
    auction_rows = await auctions().find(
        {"character_id": cid, "status": "active", "expires_at": {"$gt": now}},
        {"_id": 1, "base_price": 1, "highest_bid": 1},
    ).to_list(length=500)

    def _summarize(prices: list[Decimal]) -> tuple[int, str | None, str | None]:
        if not prices:
            return 0, None, None
        lowest = min(prices)
        avg = (sum(prices, Decimal("0.00")) / Decimal(len(prices))).quantize(Decimal("0.01"))
        return len(prices), str(lowest), str(avg)

    market_all = [dec(r.get("price")) for r in market_rows if dec(r.get("price")) > 0]
    market_other = [
        dec(r.get("price"))
        for r in market_rows
        if dec(r.get("price")) > 0 and (exclude_listing_id is None or str(r.get("_id")) != str(exclude_listing_id))
    ]
    auction_all: list[Decimal] = []
    auction_other: list[Decimal] = []
    for r in auction_rows:
        high = dec(r.get("highest_bid"))
        eff = high if high > 0 else dec(r.get("base_price"))
        if eff > 0:
            auction_all.append(eff)
            if exclude_auction_id is None or str(r.get("_id")) != str(exclude_auction_id):
                auction_other.append(eff)

    m_cnt, m_low, m_avg = _summarize(market_all)
    mo_cnt, mo_low, mo_avg = _summarize(market_other)
    a_cnt, a_low, a_avg = _summarize(auction_all)
    ao_cnt, ao_low, ao_avg = _summarize(auction_other)
    return {
        "market_active_count": m_cnt,
        "market_lowest_price": m_low,
        "market_average_price": m_avg,
        "other_market_count": mo_cnt,
        "other_market_lowest": mo_low,
        "other_market_average": mo_avg,
        "auction_active_count": a_cnt,
        "auction_lowest_price": a_low,
        "auction_average_price": a_avg,
        "other_auction_count": ao_cnt,
        "other_auction_lowest": ao_low,
        "other_auction_average": ao_avg,
    }


async def enrich_listing(row: dict, *, include_stats: bool = True) -> dict:
    card = await card_view(int(row["character_id"]))
    data = {
        "listing_id": row["_id"], "seller_id": int(row["seller_id"]), "character_id": int(row["character_id"]),
        "price": str(dec(row["price"])), "status": row.get("status"), "expires_at": row.get("expires_at").isoformat() if row.get("expires_at") else None,
        "created_at": row.get("created_at").isoformat() if row.get("created_at") else None, "card": card,
    }
    if include_stats:
        data["market_stats"] = await card_market_stats(int(row["character_id"]), exclude_listing_id=str(row["_id"]))
    return data

async def browse_listings(*, page: int = 0, rarity_id: int | None = None, query: str = "", sort: str = "newest") -> dict:
    page = max(0, min(int(page), 10000))
    filters = {"status": "active", "expires_at": {"$gt": utcnow()}}
    search = (query or "").strip()
    settings = await get_settings()
    allowed = [int(x) for x in (settings.get("marketplace_allowed_rarities") or [])]
    char_filter = {"rarity_id": {"$in": allowed}} if allowed else {}
    if search:
        if search.isdigit():
            char_filter["character_id"] = int(search)
        else:
            char_filter["name_lower"] = {"$regex": re.escape(search[:60]), "$options": "i"}
    if rarity_id is not None:
        requested_rarity = int(rarity_id)
        if allowed and requested_rarity not in allowed:
            return {"items": [], "page": page, "has_more": False, "total": 0}
        char_filter["rarity_id"] = requested_rarity
    if char_filter:
        ids = await characters().distinct("character_id", char_filter)
        filters["character_id"] = {"$in": ids} if ids else {"$in": [-1]}
    order = [("price", ASCENDING)] if sort == "price_asc" else [("price", DESCENDING)] if sort == "price_desc" else [("created_at", ASCENDING)] if sort == "oldest" else [("created_at", DESCENDING)]
    total = await marketplace().count_documents(filters)
    rows = await marketplace().find(filters).sort(order).skip(page * config.LIST_PAGE_SIZE).limit(config.LIST_PAGE_SIZE).to_list(length=config.LIST_PAGE_SIZE)
    return {"items": [await enrich_listing(x, include_stats=False) for x in rows], "page": page, "has_more": (page + 1) * config.LIST_PAGE_SIZE < total, "total": total}

def _due_marketplace_listing_query(status: str, now=None) -> dict:
    now = now or utcnow()
    return {"status": status, "$or": [
        {"recovery_next_at": {"$exists": False}},
        {"recovery_next_at": None},
        {"recovery_next_at": {"$lte": now}},
    ]}


async def _defer_marketplace_listing_recovery(listing_id: str, status: str, error: Exception | str) -> tuple[int, int] | None:
    selector = {"_id": listing_id, "status": status}
    row = await marketplace().find_one(selector, {"recovery_attempts": 1})
    if not row:
        return None
    attempts = int(row.get("recovery_attempts") or 0) + 1
    delay = min(30 * (2 ** min(attempts - 1, 10)), 1800)
    changed = await marketplace().update_one(selector, {"$set": {
        "recovery_attempts": attempts,
        "recovery_next_at": utcnow() + timedelta(seconds=delay),
        "recovery_last_error": str(error)[:500],
    }})
    if getattr(changed, "modified_count", 0) != 1:
        return None
    return attempts, delay


async def sweep_marketplace() -> dict:
    now = utcnow()
    pending_creates = await pending_ops().find(due_pending_filter("marketplace_create")).limit(100).to_list(length=100)
    repaired_creates = 0
    for op in pending_creates:
        try:
            await _process_listing_creation(op["_id"])
            repaired_creates += 1
        except Exception as exc:
            import logging
            retry = await defer_operation_retry(op["_id"], exc)
            if retry:
                logging.getLogger("nova.market").warning(
                    "Listing creation recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    op["_id"], retry[0], retry[1], str(exc)[:240],
                )
    # Repair a creator crash: if the shared user doc has escrow for the listing, activate it;
    # otherwise release nothing and mark the draft failed.
    creating = await marketplace().find(_due_marketplace_listing_query("creating", now)).limit(100).to_list(length=100)
    repaired = 0
    for row in creating:
        try:
            lock = await users().find_one({"user_id": row["seller_id"], "nova_locked_cards.listing_id": row["_id"]}, {"_id": 1})
            if lock:
                await marketplace().update_one({"_id": row["_id"], "status": "creating"}, {"$set": {"status": "active", "activated_at": now}})
            else:
                await marketplace().update_one({"_id": row["_id"], "status": "creating"}, {"$set": {"status": "failed", "finished_at": now}})
            repaired += 1
        except Exception as exc:
            import logging
            retry = await _defer_marketplace_listing_recovery(str(row["_id"]), "creating", exc)
            if retry:
                logging.getLogger("nova.market").warning(
                    "Listing creation reconciliation deferred: listing=%s attempt=%s retry_in=%ss error=%s",
                    row["_id"], retry[0], retry[1], str(exc)[:240],
                )
    expiring = await marketplace().find({"status": "active", "expires_at": {"$lte": now}}).limit(200).to_list(length=200)
    expired = 0
    for row in expiring:
        claimed = await marketplace().update_one({"_id": row["_id"], "status": "active"}, {"$set": {"status": "cancelling", "finished_reason": "expired"}})
        if claimed.modified_count != 1:
            continue
        try:
            await restore_card(int(row["seller_id"]), int(row["character_id"]), row["_id"])
            await marketplace().update_one({"_id": row["_id"], "status": "cancelling"}, {"$set": {"status": "expired", "finished_at": now}})
            expired += 1
        except Exception as exc:
            import logging
            retry = await _defer_marketplace_listing_recovery(str(row["_id"]), "cancelling", exc)
            if retry:
                logging.getLogger("nova.market").warning(
                    "Expired listing recovery deferred: listing=%s attempt=%s retry_in=%ss error=%s",
                    row["_id"], retry[0], retry[1], str(exc)[:240],
                )
    cancelling = await marketplace().find(_due_marketplace_listing_query("cancelling", now)).limit(200).to_list(length=200)
    for row in cancelling:
        try:
            await restore_card(int(row["seller_id"]), int(row["character_id"]), row["_id"])
            await marketplace().update_one({"_id": row["_id"], "status": "cancelling"}, {"$set": {"status": "cancelled" if row.get("cancelled_by") else "expired", "finished_at": now}})
        except Exception as exc:
            import logging
            retry = await _defer_marketplace_listing_recovery(str(row["_id"]), "cancelling", exc)
            if retry:
                logging.getLogger("nova.market").warning(
                    "Listing cancellation recovery deferred: listing=%s attempt=%s retry_in=%ss error=%s",
                    row["_id"], retry[0], retry[1], str(exc)[:240],
                )
    # Process purchases already claimed before a restart.
    pending = await pending_ops().find(due_pending_filter("marketplace_buy")).limit(50).to_list(length=50)
    recovered = 0
    for op in pending:
        try:
            await _process_purchase(op["_id"])
            recovered += 1
        except Exception as exc:
            # Only pending operations are deferred; terminal failures are not retried.
            import logging
            retry = await defer_operation_retry(op["_id"], exc)
            if retry:
                logging.getLogger("nova.market").warning(
                    "Marketplace purchase recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    op["_id"], retry[0], retry[1], str(exc)[:240],
                )
    return {"repaired": repaired, "expired": expired, "recovered": recovered, "repaired_creates": repaired_creates}
