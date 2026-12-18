from __future__ import annotations
from datetime import timedelta
import logging
import mimetypes
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from nova.api.schemas import TransferQuoteIn, TransferConfirmIn, ListingCreateIn, ListingActionIn, AuctionCreateIn, BidIn, AuctionActionIn, RedeemIn, DailyClaimIn, LootboxOpenIn, MinesStartIn, MinesRevealIn, MinesCashoutIn, PlinkoDropIn, ClubPurchaseIn, CashbackWithdrawIn, SlotPlayIn
from nova.api.telegram_media import avatar_response
from nova.core.security import current_user, optional_user, require_active, sign_avatar_url, verify_avatar_token
from nova.core.identity import ensure_player
from nova.core.db import users, characters, rarities, treasury, marketplace, auctions
from nova.core.cards import card_view
from nova.core.wallet import wallet_snapshot, treasury_snapshot
from nova.core.money import amount, fmt, fee_for, dec
from nova.core.settings import get_settings, mines_rules
from nova.core.transactions import transfer
from nova.core.market import create_listing, buy_listing, cancel_listing, browse_listings, get_my_listings, enrich_listing, card_market_stats
from nova.core.auction import create_auction, place_bid, cancel_auction, browse_auctions, my_auctions, enrich_auction
from nova.core.rewards import claim_daily_reward, redeem_airdrop
from nova.core.lootbox import lootbox_info, open_lootbox
from nova.core.mines import active_mines_game, start_mines, reveal_mines_cell, cashout_mines
from nova.core.plinko import drop_plinko
from nova.core.plinko_math import plinko_rules
from nova.core.leaderboard import get_leaderboard
from nova.core.time import utcnow
import config
from nova.api.media_paths import resolve_thumbnail_path

log = logging.getLogger("nova.api")

router = APIRouter(prefix="/api", tags=["public"])

@router.get("/health")
async def health():
    return {"ok": True, "service": "nova"}

@router.get("/bootstrap")
async def bootstrap(tg=Depends(current_user)):
    user_doc = await ensure_player(tg)
    snapshot = await wallet_snapshot(int(tg["id"]))
    ban = user_doc.get("ban")
    banned = bool(ban and (ban.get("permanent") or (ban.get("until") and ban.get("until") > utcnow())))
    rarities_data = await rarities().find({}, {"_id": 0, "rarity_id": 1, "name": 1, "emoji": 1, "order": 1}).sort([("order", 1), ("rarity_id", 1)]).to_list(length=200)
    return {"user": {"id": int(tg["id"]), "first_name": tg.get("first_name", "Player"), "last_name": tg.get("last_name"),
                      "username": tg.get("username"), "photo_url": tg.get("photo_url"), "is_owner": int(tg["id"]) == int(config.OWNER_ID),
                      "is_banned": banned}, "wallet": snapshot, "rarities": rarities_data,
            "start_param": tg.get("_start_param"), "marketplace_allowed_rarities": [int(x) for x in (await get_settings()).get("marketplace_allowed_rarities", [])],
            "auction_allowed_rarities": [int(x) for x in (await get_settings()).get("auction_allowed_rarities", [])],
            "settings": {"currency": "NOVA", "page_size": config.LIST_PAGE_SIZE}}

@router.get("/wallet")
async def wallet(tg=Depends(current_user)):
    await ensure_player(tg)
    return await wallet_snapshot(int(tg["id"]))

@router.post("/transfer/quote")
async def transfer_quote(payload: TransferQuoteIn, tg=Depends(current_user)):
    uid = int(tg["id"])
    await require_active(uid)
    try:
        value = amount(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    settings = await get_settings()
    if value < amount(settings["min_transfer"]):
        raise HTTPException(status_code=400, detail=f"Minimum transfer is {fmt(settings['min_transfer'])} NOVA")
    if value > amount(config.MAX_TRANSFER_AMOUNT):
        raise HTTPException(status_code=400, detail="Amount is too large")
    recipient = await users().find_one({"nova.wallet_address": payload.wallet_address}, {"user_id": 1, "display_name": 1, "first_name": 1, "username": 1, "nova.wallet_address": 1})
    if not recipient:
        raise HTTPException(status_code=404, detail="Wallet address was not found")
    if int(recipient["user_id"]) == uid:
        raise HTTPException(status_code=400, detail="You cannot transfer Nova to yourself")
    fee = fee_for(value, settings["transfer_fee_percent"], settings["transfer_fee_cap"])
    me = await wallet_snapshot(uid)
    return {"recipient": {"user_id": int(recipient["user_id"]), "name": recipient.get("display_name") or recipient.get("first_name") or "Player",
                           "username": recipient.get("username"), "wallet_address": payload.wallet_address,
                           "avatar_url": sign_avatar_url(int(recipient["user_id"]))},
            "amount": str(value), "fee": str(fee), "total_debit": str(value + fee), "available_balance": me["balance"],
            "sufficient": amount(me["balance"]) >= value + fee}

@router.post("/transfer/confirm")
async def transfer_confirm(payload: TransferConfirmIn, tg=Depends(current_user)):
    try:
        return await transfer(int(tg["id"]), payload.wallet_address, payload.amount, payload.idempotency_key, payload.comment)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/harem")
async def harem_page(page: int = 0, rarity_id: int | None = None, q: str = "", kind: str = "", tg=Depends(current_user)):
    uid = int(tg["id"])
    doc = await users().find_one({"user_id": uid}, {"harem": 1, "nova_locked_cards": 1})
    owned = list((doc or {}).get("harem") or [])
    from collections import Counter
    counts = Counter(int(x) for x in owned)
    ids = list(counts)
    # Keep the ownership restriction even for numeric ID searches. A query
    # must never turn the player's harem lookup into a catalogue-wide lookup.
    filt = {"character_id": {"$in": ids} if ids else {"$in": [-1]}}
    # Listing picker must hide disallowed rarities too; the create endpoint
    # independently revalidates the selected card, so this is not UI-only.
    allowed_ids = []
    if kind in {"market", "auction"}:
        cfg = await get_settings()
        allowed_key = "marketplace_allowed_rarities" if kind == "market" else "auction_allowed_rarities"
        allowed_ids = [int(value) for value in (cfg.get(allowed_key) or [])]
        if allowed_ids:
            filt["rarity_id"] = {"$in": allowed_ids}
    elif kind:
        raise HTTPException(status_code=400, detail="Unknown listing type")
    if rarity_id is not None:
        requested_rarity = int(rarity_id)
        if allowed_ids and requested_rarity not in allowed_ids:
            return {"items": [], "page": max(0, page), "has_more": False, "total": 0}
        filt["rarity_id"] = requested_rarity
    if q.strip():
        import re
        if q.strip().isdigit():
            requested_id = int(q.strip())
            filt["character_id"] = {"$in": [requested_id] if requested_id in counts else []}
        else:
            filt["name_lower"] = {"$regex": re.escape(q.strip()[:60]), "$options": "i"}
    total = await characters().count_documents(filt)
    rows = await characters().find(filt, {"_id": 0, "character_id": 1}).sort("character_id", 1).skip(max(0, page) * config.LIST_PAGE_SIZE).limit(config.LIST_PAGE_SIZE).to_list(length=config.LIST_PAGE_SIZE)
    items = []
    for x in rows:
        card = await __import__("nova.core.cards", fromlist=["card_view"]).card_view(int(x["character_id"]))
        card["owned_count"] = counts[int(x["character_id"])]
        items.append(card)
    return {"items": items, "page": max(0, page), "has_more": (max(0, page) + 1) * config.LIST_PAGE_SIZE < total, "total": total}


@router.get("/public-settings")
async def public_settings(tg=Depends(current_user)):
    settings = await get_settings()
    keys = [
        "transfer_fee_percent", "transfer_fee_cap", "min_transfer",
        "marketplace_fee_percent", "marketplace_fee_cap",
        "auction_fee_percent", "auction_fee_cap", "auction_extension_minutes", "auction_bid_steps",
        "home_showcase_rarity_id", "mines_dynamic_edge_max_percent",
        "nova_price_min_usd", "nova_price_max_usd",
    ]
    data = {key: settings.get(key) for key in keys}
    data["updates_channel_url"] = getattr(config, "UPDATES_CHANNEL_URL", "")
    return data


@router.get("/showcase-cards")
async def showcase_cards(tg=Depends(current_user)):
    settings = await get_settings()
    configured_id = settings.get("home_showcase_rarity_id")
    rarity_doc = None
    if configured_id is not None:
        rarity_doc = await rarities().find_one(
            {"rarity_id": int(configured_id)},
            {"_id": 0, "rarity_id": 1, "name": 1, "emoji": 1, "order": 1},
        )
    if rarity_doc is None:
        ordered = await rarities().find(
            {}, {"_id": 0, "rarity_id": 1, "name": 1, "emoji": 1, "order": 1}
        ).sort([("order", -1), ("rarity_id", -1)]).to_list(length=200)
        for cand in ordered:
            has_cards = await characters().count_documents({"rarity_id": int(cand["rarity_id"])})
            if has_cards > 0:
                rarity_doc = cand
                break
        if rarity_doc is None and ordered:
            rarity_doc = ordered[0]
    if rarity_doc is None:
        return {"rarity": None, "cards": []}

    target_rarity_id = int(rarity_doc["rarity_id"])
    rows = await characters().find(
        {"rarity_id": target_rarity_id},
        {
            "_id": 0, "character_id": 1, "name": 1, "total_gathers": 1,
            "thumbnail_path": 1, "thumbnail_file_path": 1, "thumbnail_file": 1,
            "thumbnail": 1, "image_path": 1, "file_path": 1, "media_path": 1,
        },
    ).sort("character_id", -1).limit(80).to_list(length=80)

    with_resolved_thumb = []
    with_stored_path = []
    others = []
    for doc in rows:
        stored_path = next((doc.get(key) for key in (
            "thumbnail_path", "thumbnail_file_path", "thumbnail_file", "thumbnail",
            "image_path", "file_path", "media_path",
        ) if doc.get(key)), None)
        cid = int(doc["character_id"])
        item = {
            "character_id": cid,
            "name": str(doc.get("name") or f"Card #{cid}"),
            "total_gathers": int(doc.get("total_gathers") or 0),
            "rarity": rarity_doc,
            "thumbnail_url": f"/api/media/cards/{cid}",
        }
        if stored_path and resolve_thumbnail_path(stored_path, config.GAME_MEDIA_STORAGE_DIR, config.NOVA_THUMBNAIL_DIR) is not None:
            with_resolved_thumb.append(item)
        elif stored_path:
            with_stored_path.append(item)
        else:
            others.append(item)

    pool = with_resolved_thumb or with_stored_path or others
    if len(pool) > 12:
        pool = secrets.SystemRandom().sample(pool, 12)
    else:
        secrets.SystemRandom().shuffle(pool)
    return {"rarity": rarity_doc, "cards": pool}


@router.get("/cards/{character_id}/market-stats")
async def card_market_statistics(character_id: int, tg=Depends(current_user)):
    try:
        card = await card_view(int(character_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    stats = await card_market_stats(int(character_id))
    return {
        "character_id": int(character_id),
        "name": card.get("name"),
        "total_gathers": int(card.get("total_gathers") or 0),
        "rarity": card.get("rarity") or {},
        "price_range": card.get("price_range"),
        "market_stats": stats,
    }

@router.get("/marketplace/item/{listing_id}")
async def marketplace_detail(listing_id: str, tg=Depends(current_user)):
    from nova.core.market import enrich_listing
    row = await marketplace().find_one({"_id": listing_id, "status": "active", "expires_at": {"$gt": utcnow()}})
    if not row:
        raise HTTPException(status_code=404, detail="Marketplace listing is no longer available")
    cfg = await get_settings()
    allowed = {int(x) for x in (cfg.get("marketplace_allowed_rarities") or [])}
    if allowed:
        card = await characters().find_one({"character_id": int(row["character_id"])}, {"rarity_id": 1}) or {}
        if int(card.get("rarity_id", -1)) not in allowed:
            raise HTTPException(status_code=404, detail="This rarity is no longer available in the Marketplace")
    return await enrich_listing(row)

@router.get("/auctions/item/{auction_id}")
async def auction_detail(auction_id: str, tg=Depends(current_user)):
    from nova.core.auction import enrich_auction
    row = await auctions().find_one({"_id": auction_id, "status": "active", "expires_at": {"$gt": utcnow()}})
    if not row:
        raise HTTPException(status_code=404, detail="Auction is no longer available")
    cfg = await get_settings()
    allowed = {int(x) for x in (cfg.get("auction_allowed_rarities") or [])}
    if allowed:
        card = await characters().find_one({"character_id": int(row["character_id"])}, {"rarity_id": 1}) or {}
        if int(card.get("rarity_id", -1)) not in allowed:
            raise HTTPException(status_code=404, detail="This rarity is no longer available in the Auction House")
    return await enrich_auction(row)

@router.get("/marketplace")
async def marketplace_page(page: int = 0, rarity_id: int | None = None, q: str = "", sort: str = "newest", tg=Depends(current_user)):
    return await browse_listings(page=page, rarity_id=rarity_id, query=q, sort=sort)

@router.get("/marketplace/mine")
async def marketplace_mine(tg=Depends(current_user)):
    return await get_my_listings(int(tg["id"]))

@router.post("/marketplace/listings")
async def marketplace_create(payload: ListingCreateIn, tg=Depends(current_user)):
    try:
        return await create_listing(int(tg["id"]), payload.character_id, payload.price, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/marketplace/buy")
async def marketplace_buy(payload: ListingActionIn, tg=Depends(current_user)):
    try:
        return await buy_listing(int(tg["id"]), payload.listing_id, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/marketplace/cancel")
async def marketplace_cancel(payload: ListingActionIn, tg=Depends(current_user)):
    try:
        return await cancel_listing(int(tg["id"]), payload.listing_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/auctions")
async def auctions_page(page: int = 0, rarity_id: int | None = None, q: str = "", sort: str = "newest", tg=Depends(current_user)):
    return await browse_auctions(page=page, rarity_id=rarity_id, query=q, sort=sort)

@router.get("/auctions/mine")
async def auctions_mine(tg=Depends(current_user)):
    return await my_auctions(int(tg["id"]))

@router.post("/auctions")
async def auction_create(payload: AuctionCreateIn, tg=Depends(current_user)):
    try:
        return await create_auction(int(tg["id"]), payload.character_id, payload.base_price, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/auctions/bid")
async def auction_bid(payload: BidIn, tg=Depends(current_user)):
    try:
        return await place_bid(int(tg["id"]), payload.auction_id, payload.amount, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/auctions/cancel")
async def auction_cancel(payload: AuctionActionIn, tg=Depends(current_user)):
    try:
        return await cancel_auction(int(tg["id"]), payload.auction_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/daily-reward")
async def daily_info(tg=Depends(current_user)):
    from nova.core.rewards import _prepare_daily_window
    settings = await get_settings()
    row = await _prepare_daily_window(int(tg["id"]))
    count = int(row.get("count", 0))
    reset_at = row.get("reset_at")
    return {"count": count, "limit": int(settings["daily_claims"]), "remaining_claims": max(0, int(settings["daily_claims"]) - count),
            "reset_at": reset_at.isoformat() if reset_at else None, "reward_min": str(settings["daily_reward_min"]), "reward_max": str(settings["daily_reward_max"])}

@router.post("/daily-reward/claim")
async def daily_claim(payload: DailyClaimIn, tg=Depends(current_user)):
    try:
        return await claim_daily_reward(int(tg["id"]), payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/airdrops/redeem")
async def airdrop_redeem(payload: RedeemIn, tg=Depends(current_user)):
    try:
        return await redeem_airdrop(int(tg["id"]), payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/lootbox")
async def lootbox_status(tg=Depends(current_user)):
    return await lootbox_info(int(tg["id"]))


@router.post("/lootbox/open")
async def lootbox_open(payload: LootboxOpenIn, tg=Depends(current_user)):
    try:
        return await open_lootbox(int(tg["id"]), payload.idempotency_key, payload.box_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/mines/rules")
async def mines_settings(tg=Depends(current_user)):
    rules = mines_rules(await get_settings())
    return {
        "min_bet": str(rules["min_bet"]),
        "max_bet": str(rules["max_bet"]),
        "house_edge_percent": rules["house_edge_percent"],
        "dynamic_edge_max_percent": rules["dynamic_edge_max_percent"],
        "custom_min_bombs": rules["custom_min_bombs"],
        "custom_max_bombs": rules["custom_max_bombs"],
    }


@router.get("/mines/active")
async def mines_active(tg=Depends(current_user)):
    try:
        return await active_mines_game(int(tg["id"]))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/mines/start")
async def mines_start(payload: MinesStartIn, tg=Depends(current_user)):
    try:
        return await start_mines(int(tg["id"]), payload.mode, payload.stake, payload.idempotency_key, payload.custom_bombs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/mines/reveal")
async def mines_reveal(payload: MinesRevealIn, tg=Depends(current_user)):
    try:
        return await reveal_mines_cell(int(tg["id"]), payload.game_id, payload.cell)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/mines/cancel")
async def mines_cancel(payload: MinesCashoutIn, tg=Depends(current_user)):
    from nova.core.mines import cancel_mines
    try:
        return await cancel_mines(int(tg["id"]), payload.game_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/mines/cashout")
async def mines_cashout(payload: MinesCashoutIn, tg=Depends(current_user)):
    try:
        return await cashout_mines(int(tg["id"]), payload.game_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/plinko/rules")
async def plinko_settings(tg=Depends(current_user)):
    rules = plinko_rules(await get_settings())
    return {
        "enabled": rules["enabled"],
        "min_bet": str(rules["min_bet"]),
        "max_bet": str(rules["max_bet"]),
        "house_edge_percent": float(rules["house_edge_percent"]),
        "rows": rules["rows"],
        "multipliers": {
            risk: [str(value) for value in table]
            for risk, table in rules["multipliers"].items()
        },
    }


@router.post("/plinko/drop")
async def plinko_drop(payload: PlinkoDropIn, tg=Depends(current_user)):
    try:
        return await drop_plinko(int(tg["id"]), payload.risk, payload.stake, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/club")
async def nova_club_status(tg=Depends(current_user)):
    from nova.core.club import club_status
    return await club_status(int(tg["id"]))

@router.post("/club/purchase")
async def nova_club_purchase(payload: ClubPurchaseIn, tg=Depends(current_user)):
    from nova.core.club import purchase_club
    try:
        return await purchase_club(int(tg["id"]), payload.days, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/club/login-reward/claim")
async def nova_club_claim_reward(tg=Depends(current_user)):
    from nova.core.club import claim_login_reward
    try:
        return await claim_login_reward(int(tg["id"]))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/club/cashback/withdraw")
async def nova_cashback_withdraw(payload: CashbackWithdrawIn, tg=Depends(current_user)):
    from nova.core.club import withdraw_cashback
    try:
        return await withdraw_cashback(int(tg["id"]), payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/slot/rules")
async def slot_settings(tg=Depends(current_user)):
    from nova.core.slot import slot_rules
    return await slot_rules()

@router.post("/slot/play")
async def slot_play(payload: SlotPlayIn, tg=Depends(current_user)):
    from nova.core.slot import play_slot
    try:
        return await play_slot(int(tg["id"]), payload.stake, payload.idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/leaderboard")
async def leaderboard(kind: str = "wealth", tg=Depends(current_user)):
    try:
        return await get_leaderboard(kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/profile/{user_id}")
async def profile(user_id: int, tg=Depends(current_user)):
    doc = await users().find_one({"user_id": int(user_id)}, {"user_id": 1, "display_name": 1, "first_name": 1, "username": 1})
    if not doc:
        raise HTTPException(status_code=404, detail="Player not found")
    return {"user_id": user_id, "name": doc.get("display_name") or doc.get("first_name") or "Player", "username": doc.get("username"), "avatar_url": sign_avatar_url(user_id)}

@router.get("/telegram-avatar/{user_id}")
async def telegram_avatar(
    user_id: int,
    exp: int | None = Query(default=None),
    sig: str | None = Query(default=None),
    tg=Depends(optional_user),
):
    if tg is None and not verify_avatar_token(user_id, exp, sig):
        raise HTTPException(status_code=401, detail="Open Nova from Telegram to continue")
    return await avatar_response(user_id)

@router.get("/rarities")
async def rarity_list(tg=Depends(current_user)):
    rows = await rarities().find({}, {"_id": 0, "rarity_id": 1, "name": 1, "emoji": 1, "order": 1}).sort([("order", 1), ("rarity_id", 1)]).to_list(length=200)
    return rows

@router.get("/media/cards/{character_id}")
async def card_thumbnail(character_id: int):
    # Public catalog images are requested by native <img> tags, which cannot
    # attach the Mini App's Telegram authorization header. No player-specific
    # data is exposed here; only files resolved inside the configured media tree.
    doc = await characters().find_one(
        {"character_id": int(character_id)},
        {"thumbnail_path": 1, "thumbnail_file_path": 1, "thumbnail": 1, "image_path": 1,
         "thumbnail_file": 1, "file_path": 1, "media_path": 1},
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Card thumbnail is not available")

    stored_path = next((doc.get(key) for key in (
        "thumbnail_path", "thumbnail_file_path", "thumbnail_file", "thumbnail",
        "image_path", "file_path", "media_path",
    ) if doc.get(key)), None)
    target = resolve_thumbnail_path(stored_path, config.GAME_MEDIA_STORAGE_DIR, config.NOVA_THUMBNAIL_DIR)
    if target is None:
        log.warning(
            "Card thumbnail unavailable: character_id=%s stored_path=%r media_root=%s thumbnail_root=%s",
            character_id, stored_path, config.GAME_MEDIA_STORAGE_DIR, config.NOVA_THUMBNAIL_DIR,
        )
        raise HTTPException(status_code=404, detail="Card thumbnail file is unavailable")

    media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    return FileResponse(
        target,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )
