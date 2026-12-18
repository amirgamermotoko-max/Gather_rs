from __future__ import annotations
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
import re
from pymongo import ASCENDING, DESCENDING
import config
from nova.core.db import auctions, marketplace, users, characters, pending_ops, wallets_ledger
from nova.core.cards import lock_card, restore_card, transfer_locked_card, has_locked_card, card_view
from nova.core.money import amount, fmt, dec, mongo, fee_for, subtract_amount
from nova.core.wallet import reserve_wallet, release_wallet, consume_locked, apply_wallet_delta, change_treasury, add_recent_transaction
from nova.core.operations import begin_idempotent, find_idempotent, update_operation, complete_operation, fail_operation, operation_result
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.time import utcnow
from nova.core.logging import transaction_log
from nova.core.market import card_market_stats

async def _min_increment(current: Decimal, settings: dict) -> Decimal:
    value = amount(current)
    for bracket in settings.get("auction_bid_steps") or []:
        lower = amount(bracket.get("min", 0))
        upper = bracket.get("max")
        if value >= lower and (upper is None or value < amount(upper)):
            return amount(bracket["step"])
    return amount((settings.get("auction_bid_steps") or [{"step": 1}])[-1]["step"])

async def _process_auction_creation(opid: str) -> dict:
    op = await operation_result(opid)
    if not op:
        raise ValueError("Auction operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"auction_id": opid}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Auction creation failed")
    p = op.get("payload") or {}
    seller_id, character_id, base = int(p["seller_id"]), int(p["character_id"]), amount(p["base_price"])
    settings = await get_settings()
    fee_percent, fee_cap = float(settings["auction_fee_percent"]), amount(settings["auction_fee_cap"])
    now = utcnow()
    row = {"_id": opid, "seller_id": seller_id, "character_id": character_id,
           "base_price": mongo(base), "highest_bid": mongo(Decimal("0.00")), "highest_bidder_id": None,
           "bid_version": 0, "fee_percent": fee_percent, "fee_cap": mongo(fee_cap),
           "status": "creating", "created_at": now, "expires_at": now + timedelta(hours=config.AUCTION_TTL_HOURS)}
    await auctions().update_one({"_id": opid}, {"$setOnInsert": row}, upsert=True)
    existing = await auctions().find_one({"_id": opid}) or row
    if existing.get("status") == "active":
        result = {"auction_id": opid, "base_price": str(base), "expires_at": existing["expires_at"].isoformat()}
        await complete_operation(opid, result=result)
        return result
    if existing.get("status") != "creating":
        raise ValueError("Auction is no longer available for activation")
    if not await lock_card(seller_id, character_id, opid):
        await auctions().update_one({"_id": opid, "status": "creating"}, {"$set": {"status": "failed", "finished_at": utcnow()}})
        await fail_operation(opid, "That card is not available in your harem")
        raise ValueError("That card is not available in your harem")
    await auctions().update_one({"_id": opid, "status": "creating"}, {"$set": {"status": "active", "activated_at": utcnow()}})
    existing = await auctions().find_one({"_id": opid}) or row
    result = {"auction_id": opid, "base_price": str(base), "expires_at": existing["expires_at"].isoformat()}
    await complete_operation(opid, result=result)
    return result

async def create_auction(seller_id: int, character_id: int, base_value, key: str) -> dict:
    seller_id, character_id = int(seller_id), int(character_id)
    await require_active(seller_id)
    base = amount(base_value)
    if base <= 0 or base > amount(config.MAX_LISTING_PRICE):
        raise ValueError("Invalid auction starting price")
    card = await card_view(character_id)
    settings = await get_settings()
    allowed = {int(x) for x in (settings.get("auction_allowed_rarities") or [])}
    character = await characters().find_one({"character_id": character_id}, {"rarity_id": 1}) or {}
    rarity_id = int(character.get("rarity_id", -1))
    if allowed and rarity_id not in allowed:
        raise ValueError("This rarity is not currently allowed in the Auction House")
    floor = amount((card.get("price_range") or {}).get("min") or 0)
    if base < floor:
        raise ValueError(f"Minimum starting price for this rarity is {fmt(floor)} NOVA")
    opid, _idem, _created = await begin_idempotent(seller_id, key, "auction_create", {
        "seller_id": seller_id, "character_id": character_id, "base_price": str(base),
    })
    return await _process_auction_creation(opid)

async def _process_bid(opid: str) -> dict:
    op = await operation_result(opid)
    if not op:
        raise ValueError("Bid operation not found")
    p = op.get("payload") or {}
    auction_id = p["auction_id"]
    bidder_id = int(p["bidder_id"])
    new_bid = amount(p["new_bid"])
    reserve_amount = amount(p["reserve_amount"])
    reserve_id = f"{opid}:reserve"
    try:
        await reserve_wallet(bidder_id, reserve_id, reserve_amount)
    except ValueError as exc:
        await fail_operation(opid, str(exc))
        raise
    await update_operation(opid, step="bidder_funds_locked")

    row = await auctions().find_one({"_id": auction_id})
    if not row:
        await release_wallet(bidder_id, f"{opid}:rollback", reserve_amount)
        await fail_operation(opid, "Auction no longer exists")
        raise ValueError("Auction no longer exists")
    old_version = int(p["old_version"])
    # The requested bid is either already persisted (retry after crash) or the CAS is attempted.
    persisted = (int(row.get("bid_version") or 0) == old_version + 1
                 and int(row.get("highest_bidder_id") or 0) == bidder_id
                 and dec(row.get("highest_bid")) == new_bid)
    if not persisted:
        if row.get("status") != "active" or int(row.get("bid_version") or 0) != old_version:
            # A newer bid won the race. Release this operation's reservation.
            await release_wallet(bidder_id, f"{opid}:rollback", reserve_amount)
            await fail_operation(opid, "A higher bid was accepted before this one")
            raise ValueError("A higher bid was accepted before this one")
        expiry = row.get("expires_at")
        settings = await get_settings()
        extension = int(settings.get("auction_extension_minutes") or 0)
        now = utcnow()
        if expiry and extension > 0 and (expiry - now).total_seconds() <= extension * 60:
            expiry = expiry + timedelta(minutes=extension)
        else:
            expiry = expiry
        result = await auctions().update_one(
            {"_id": auction_id, "status": "active", "bid_version": old_version},
            {"$set": {"highest_bid": mongo(new_bid), "highest_bidder_id": bidder_id,
                      "expires_at": expiry, "last_bid_at": now}, "$inc": {"bid_version": 1}},
        )
        if result.modified_count != 1:
            await release_wallet(bidder_id, f"{opid}:rollback", reserve_amount)
            await fail_operation(opid, "A higher bid was accepted before this one")
            raise ValueError("A higher bid was accepted before this one")
        persisted = True
    await update_operation(opid, step="bid_accepted")
    old_bidder = p.get("old_bidder_id")
    old_amount = amount(p.get("old_bid_amount") or 0)
    if old_bidder and old_amount > 0 and int(old_bidder) != bidder_id:
        # A different bidder has been outbid, so their complete reservation is
        # released. When the current bidder raises their own bid, the old lock
        # remains and only the difference was newly reserved.
        await release_wallet(int(old_bidder), f"{opid}:release_previous", old_amount)
    await transaction_log("Auction bid", {"Operation": opid, "Auction": auction_id, "Bidder": bidder_id, "Bid": fmt(new_bid),
                                            "Previous bidder": old_bidder or "—", "Previous bid": fmt(old_amount)}, event_id=opid)
    await complete_operation(opid, result={"auction_id": auction_id, "bid": str(new_bid), "status": "accepted"})
    return {"operation_id": opid, "status": "accepted", "bid": str(new_bid), "auction_id": auction_id}

async def place_bid(bidder_id: int, auction_id: str, bid_value, key: str) -> dict:
    bidder_id = int(bidder_id)
    value = amount(bid_value)
    existing = await find_idempotent(bidder_id, key, "auction_bid")
    if existing:
        p = existing.get("payload") or {}
        if p.get("auction_id") != auction_id or str(p.get("new_bid")) != str(value):
            raise ValueError("This idempotency key has already been used for a different bid")
        op = await operation_result(existing["operation_id"])
        if op and op.get("status") == "complete":
            return {"operation_id": existing["operation_id"], "status": "accepted", "duplicate": True, **(op.get("result") or {})}
        if op and op.get("status") == "failed":
            raise ValueError(op.get("error") or "Bid rejected")
        return await _process_bid(existing["operation_id"])
    await require_active(bidder_id)
    if value <= 0:
        raise ValueError("Bid must be greater than zero")
    row = await auctions().find_one({"_id": auction_id, "status": "active", "expires_at": {"$gt": utcnow()}})
    if not row:
        raise ValueError("This auction is no longer active")
    seller_id = int(row["seller_id"])
    if seller_id == bidder_id:
        raise ValueError("You cannot bid on your own auction")
    old_bidder = row.get("highest_bidder_id")
    old_bid = dec(row.get("highest_bid"))
    current_version = int(row.get("bid_version") or 0)
    if old_bidder:
        settings = await get_settings()
        minimum = old_bid + await _min_increment(old_bid, settings)
    else:
        minimum = dec(row["base_price"])
    if value < minimum:
        raise ValueError(f"Your bid must be at least {fmt(minimum)} NOVA")
    if old_bidder and int(old_bidder) == bidder_id:
        reserve_value = value - old_bid
    else:
        reserve_value = value
    if reserve_value <= 0:
        raise ValueError("New bid must be higher than your current bid")
    opid, _idrow, created = await begin_idempotent(bidder_id, key, "auction_bid", {
        "auction_id": auction_id, "bidder_id": bidder_id, "new_bid": str(value),
        "reserve_amount": str(reserve_value), "old_bidder_id": int(old_bidder) if old_bidder else None,
        "old_bid_amount": str(old_bid), "old_version": current_version,
    })
    op = await operation_result(opid)
    if not created and op and op.get("status") == "complete":
        return {"operation_id": opid, "status": "accepted", "duplicate": True, **(op.get("result") or {})}
    if op and op.get("status") == "failed":
        raise ValueError(op.get("error") or "Bid rejected")
    return await _process_bid(opid)

async def cancel_auction(user_id: int, auction_id: str) -> dict:
    row = await auctions().find_one({"_id": auction_id, "seller_id": int(user_id), "status": {"$in": ["active", "cancelling"]}})
    if not row:
        raise ValueError("Active auction not found")
    if row.get("status") == "active":
        claimed = await auctions().update_one({"_id": auction_id, "seller_id": int(user_id), "status": "active"}, {"$set": {"status": "cancelling", "cancelled_at": utcnow()}})
        if claimed.modified_count != 1:
            raise ValueError("This auction is already settling or has ended")
    row = await auctions().find_one({"_id": auction_id}) or row
    if row.get("highest_bidder_id") and dec(row.get("highest_bid")) > 0:
        await release_wallet(int(row["highest_bidder_id"]), f"auction:{auction_id}:cancel-release:{int(row.get('bid_version') or 0)}", dec(row["highest_bid"]))
    await restore_card(int(user_id), int(row["character_id"]), auction_id)
    await auctions().update_one({"_id": auction_id, "status": "cancelling"}, {"$set": {"status": "cancelled", "finished_at": utcnow()}})
    return {"auction_id": auction_id, "status": "cancelled"}

async def _settle_auction(row: dict) -> None:
    auction_id = row["_id"]
    claimed = await auctions().update_one({"_id": auction_id, "status": "active", "expires_at": {"$lte": utcnow()}}, {"$set": {"status": "settling", "settlement_started_at": utcnow()}})
    if claimed.modified_count != 1:
        row = await auctions().find_one({"_id": auction_id}) or row
        if row.get("status") != "settling":
            return
    row = await auctions().find_one({"_id": auction_id}) or row
    bidder = row.get("highest_bidder_id")
    bid = dec(row.get("highest_bid"))
    seller = int(row["seller_id"])
    cid = int(row["character_id"])
    if bidder and bid > 0:
        opid = f"auction-settle:{auction_id}"
        # One deterministic operation id is used, so scheduler restarts can safely replay it.
        existing = await pending_ops().find_one({"_id": opid})
        if not existing:
            settings = await get_settings()
            fee = fee_for(bid, row.get("fee_percent", settings["auction_fee_percent"]), dec(row.get("fee_cap", mongo(settings["auction_fee_cap"]))))
            await pending_ops().update_one({"_id": opid}, {"$setOnInsert": {"kind": "auction_settle", "status": "pending", "step": "started",
                "payload": {"auction_id": auction_id, "seller_id": seller, "buyer_id": int(bidder), "character_id": cid,
                            "bid": str(bid), "fee": str(fee), "net": str(subtract_amount(bid, fee)), "bid_version": int(row.get("bid_version") or 0)},
                "created_at": utcnow(), "updated_at": utcnow()}}, upsert=True)
        await process_auction_settlement(opid)
    else:
        await restore_card(seller, cid, auction_id)
        await auctions().update_one({"_id": auction_id, "status": "settling"}, {"$set": {"status": "unsold", "finished_at": utcnow()}})
        await transaction_log("Auction unsold", {"Auction": auction_id, "Seller": seller, "Card": f"#{cid}"})

async def process_auction_settlement(opid: str) -> None:
    op = await pending_ops().find_one({"_id": opid})
    if not op or op.get("status") == "complete":
        return
    p = op["payload"]
    auction_id = p["auction_id"]
    seller, buyer, cid = int(p["seller_id"]), int(p["buyer_id"]), int(p["character_id"])
    bid, fee, net = amount(p["bid"]), amount(p["fee"]), amount(p["net"])
    if not await has_locked_card(seller, auction_id):
        raise RuntimeError("Seller card escrow is missing; auction settlement paused for reconciliation")
    await consume_locked(buyer, f"{opid}:buyer-locked", bid)
    await pending_ops().update_one({"_id": opid}, {"$set": {"step": "buyer_locked_consumed", "updated_at": utcnow()}})
    await apply_wallet_delta(seller, f"{opid}:seller", net)
    if fee:
        await change_treasury(f"{opid}:treasury", fee)
    if not await transfer_locked_card(seller, buyer, cid, auction_id):
        raise RuntimeError("Card transfer did not complete; auction settlement remains pending")
    now = utcnow()
    await add_recent_transaction(buyer, {"id": opid, "type": "auction_win", "amount": str(bid), "peer_id": seller, "character_id": cid, "at": now}, f"recent:{opid}:buyer")
    await add_recent_transaction(seller, {"id": opid, "type": "auction_sale", "amount": str(net), "fee": str(fee), "peer_id": buyer, "character_id": cid, "at": now}, f"recent:{opid}:seller")
    await auctions().update_one({"_id": auction_id, "status": "settling"}, {"$set": {"status": "sold", "winner_id": buyer, "final_price": mongo(bid), "fee": mongo(fee), "seller_net": mongo(net), "finished_at": now}})
    await wallets_ledger().update_one({"_id": opid}, {"$setOnInsert": {"kind": "auction", "from_id": buyer, "to_id": seller, "amount": mongo(bid), "fee": mongo(fee), "created_at": now, "expire_at": now + timedelta(days=14)}}, upsert=True)
    await transaction_log("Auction settled", {"Operation": opid, "Auction": auction_id, "Winner": buyer, "Seller": seller, "Card": f"#{cid}", "Winning bid": fmt(bid), "Fee": fmt(fee), "Seller received": fmt(net)}, event_id=opid)
    await pending_ops().update_one({"_id": opid}, {"$set": {"status": "complete", "step": "complete", "completed_at": now, "updated_at": now, "expires_at": now + timedelta(days=7)}})

async def enrich_auction(row: dict, *, include_stats: bool = True) -> dict:
    card = await card_view(int(row["character_id"]))
    settings = await get_settings()
    highest = dec(row.get("highest_bid"))
    current = highest if highest > 0 else dec(row["base_price"])
    minimum_next = current if not row.get("highest_bidder_id") else current + await _min_increment(highest, settings)
    data = {
        "auction_id": row["_id"], "seller_id": int(row["seller_id"]), "character_id": int(row["character_id"]),
        "base_price": str(dec(row["base_price"])), "highest_bid": str(highest), "minimum_next_bid": str(minimum_next),
        "highest_bidder_id": row.get("highest_bidder_id"), "bid_version": int(row.get("bid_version") or 0),
        "status": row.get("status"), "expires_at": row.get("expires_at").isoformat() if row.get("expires_at") else None,
        "created_at": row.get("created_at").isoformat() if row.get("created_at") else None, "card": card,
    }
    if include_stats:
        data["market_stats"] = await card_market_stats(int(row["character_id"]), exclude_auction_id=str(row["_id"]))
    return data

async def browse_auctions(*, page: int = 0, rarity_id: int | None = None, query: str = "", sort: str = "newest") -> dict:
    page = max(0, min(int(page), 10000))
    filters = {"status": "active", "expires_at": {"$gt": utcnow()}}
    search = (query or "").strip()
    settings = await get_settings()
    allowed = [int(x) for x in (settings.get("auction_allowed_rarities") or [])]
    char_filter = {"rarity_id": {"$in": allowed}} if allowed else {}
    if search:
        char_filter["character_id"] = int(search) if search.isdigit() else {"$exists": True}
        if not search.isdigit():
            char_filter["name_lower"] = {"$regex": re.escape(search[:60]), "$options": "i"}
    if rarity_id is not None:
        requested_rarity = int(rarity_id)
        if allowed and requested_rarity not in allowed:
            return {"items": [], "page": page, "has_more": False, "total": 0}
        char_filter["rarity_id"] = requested_rarity
    if char_filter:
        ids = await characters().distinct("character_id", char_filter)
        filters["character_id"] = {"$in": ids} if ids else {"$in": [-1]}
    total = await auctions().count_documents(filters)
    if sort in {"price_asc", "price_desc"}:
        direction = ASCENDING if sort == "price_asc" else DESCENDING
        pipeline = [
            {"$match": filters},
            {"$addFields": {"_sort_price": {"$cond": [{"$gt": [{"$ifNull": ["$highest_bid", 0]}, 0]}, "$highest_bid", "$base_price"]}}},
            {"$sort": {"_sort_price": direction, "created_at": DESCENDING}},
            {"$skip": page * config.LIST_PAGE_SIZE}, {"$limit": config.LIST_PAGE_SIZE},
            {"$project": {"_sort_price": 0}},
        ]
        rows = await (await auctions().aggregate(pipeline)).to_list(length=config.LIST_PAGE_SIZE)
    else:
        order = [("created_at", ASCENDING)] if sort == "oldest" else [("created_at", DESCENDING)]
        rows = await auctions().find(filters).sort(order).skip(page * config.LIST_PAGE_SIZE).limit(config.LIST_PAGE_SIZE).to_list(length=config.LIST_PAGE_SIZE)
    return {"items": [await enrich_auction(x, include_stats=False) for x in rows], "page": page, "has_more": (page + 1) * config.LIST_PAGE_SIZE < total, "total": total}

async def my_auctions(user_id: int) -> list[dict]:
    rows = await auctions().find({"seller_id": int(user_id), "status": "active"}).sort("created_at", DESCENDING).limit(100).to_list(length=100)
    return [await enrich_auction(x) for x in rows]

async def sweep_auctions() -> dict:
    now = utcnow()
    pending_creates = await pending_ops().find({"kind": "auction_create", "status": "pending"}).limit(100).to_list(length=100)
    repaired_creates = 0
    for op in pending_creates:
        try:
            await _process_auction_creation(op["_id"])
            repaired_creates += 1
        except Exception:
            import logging; logging.getLogger("nova.auction").exception("auction creation recovery %s", op["_id"])
    creating = await auctions().find({"status": "creating"}).limit(100).to_list(length=100)
    for row in creating:
        exists = await users().find_one({"user_id": row["seller_id"], "nova_locked_cards.listing_id": row["_id"]}, {"_id": 1})
        await auctions().update_one({"_id": row["_id"], "status": "creating"}, {"$set": {"status": "active" if exists else "failed", "activated_at": now}})
    due = await auctions().find({"status": "active", "expires_at": {"$lte": now}}).limit(100).to_list(length=100)
    settling_rows = await auctions().find({"status": "settling"}).limit(100).to_list(length=100)
    for row in due + settling_rows:
        await _settle_auction(row)
    cancelling = await auctions().find({"status": "cancelling"}).limit(100).to_list(length=100)
    for row in cancelling:
        if row.get("highest_bidder_id") and dec(row.get("highest_bid")) > 0:
            await release_wallet(int(row["highest_bidder_id"]), f"auction:{row['_id']}:cancel-release:{int(row.get('bid_version') or 0)}", dec(row["highest_bid"]))
        await restore_card(int(row["seller_id"]), int(row["character_id"]), row["_id"])
        await auctions().update_one({"_id": row["_id"], "status": "cancelling"}, {"$set": {"status": "cancelled", "finished_at": now}})
    pending_bids = await pending_ops().find({"kind": "auction_bid", "status": "pending"}).limit(100).to_list(length=100)
    recovered_bids = 0
    for op in pending_bids:
        try:
            await _process_bid(op["_id"])
            recovered_bids += 1
        except Exception:
            import logging; logging.getLogger("nova.auction").exception("bid recovery %s", op["_id"])
    pending_settles = await pending_ops().find({"kind": "auction_settle", "status": "pending"}).limit(100).to_list(length=100)
    for op in pending_settles:
        try:
            await process_auction_settlement(op["_id"])
        except Exception:
            import logging; logging.getLogger("nova.auction").exception("settlement recovery %s", op["_id"])
    return {"expired": len(due), "recovered_bids": recovered_bids, "repaired_creates": repaired_creates, "settling_retried": len(settling_rows)}
