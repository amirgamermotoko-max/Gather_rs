from __future__ import annotations

import secrets
from decimal import Decimal
from pymongo.errors import DuplicateKeyError

from nova.core.db import (
    lootbox_free_campaigns, lootbox_free_claims, pending_ops, users, characters, rarities,
)
from nova.core.money import amount, fmt
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.operations import begin_idempotent, find_idempotent, complete_operation, fail_operation
from nova.core.time import utcnow
from nova.core.cards import card_view
from nova.core.logging import transaction_log


def _choose_prize(prizes: list[dict]) -> dict:
    """Choose from a validated 100% pool using integer basis points."""
    roll = secrets.randbelow(10_000)
    cursor = 0
    for prize in prizes:
        cursor += int(Decimal(str(prize["chance"])) * 100)
        if roll < cursor:
            return prize
    # The validator enforces a 100.00% pool. This is only a defensive fallback.
    return prizes[-1]


async def free_opens_available(user_id: int, box_id: str | None = None) -> int:
    campaign_filter = {}
    if box_id is not None:
        campaign_filter = {"$or": [{"box_id": str(box_id)}, {"box_id": {"$exists": False}}]}
    campaigns = await lootbox_free_campaigns().find(campaign_filter, {"_id": 1}).to_list(length=10000)
    campaign_ids = [row["_id"] for row in campaigns]
    if not campaign_ids:
        return 0
    claimed = await lootbox_free_claims().count_documents({"user_id": int(user_id), "campaign_id": {"$in": campaign_ids}})
    return max(0, len(campaign_ids) - int(claimed))


async def _describe_prizes(prize_rows: list[dict], rarity_names: dict[int, str]) -> list[dict]:
    prizes = []
    for prize in prize_rows or []:
        descriptions = []
        for reward in prize.get("rewards") or []:
            if reward.get("type") == "nova":
                descriptions.append(f"{fmt(reward.get('amount'))} NOVA")
            elif reward.get("type") == "cards":
                rarity = rarity_names.get(int(reward.get("rarity_id", -1)), "Unknown rarity")
                quantity = int(reward.get("quantity", 1))
                descriptions.append(f"{quantity} × {rarity} card" + ("s" if quantity != 1 else ""))
        # Chance values intentionally remain server-side.
        prizes.append({"name": prize.get("name", "Prize"), "description": " + ".join(descriptions)})
    return prizes


async def lootbox_info(user_id: int) -> dict:
    settings = await get_settings()
    free_count = await free_opens_available(user_id)
    rarity_rows = await rarities().find({}, {"_id": 0, "rarity_id": 1, "name": 1, "emoji": 1}).to_list(length=500)
    rarity_names = {int(x["rarity_id"]): f"{x.get('emoji') or ''} {x.get('name') or 'Rarity'}".strip() for x in rarity_rows}
    doc = await users().find_one({"user_id": int(user_id)}, {"nova.lootbox_inventory": 1}) or {}
    inventory = ((doc.get("nova") or {}).get("lootbox_inventory") or {})
    configured_boxes = settings.get("lootboxes") or []
    boxes = []
    for box in configured_boxes:
        if not box.get("enabled"):
            continue
        boxes.append({
            "id": str(box["id"]), "name": str(box.get("name") or "LootBox"),
            "price": str(amount(box.get("price", 0))), "theme_color": box.get("theme_color") or "#8c7dff",
            "preset": str(box.get("preset") or "custom"),
            "prizes": await _describe_prizes(box.get("prizes") or [], rarity_names),
            "inventory": int(inventory.get(str(box["id"])) or 0),
            "free_opens": await free_opens_available(user_id, str(box["id"])),
        })
    legacy = not configured_boxes and bool(settings.get("lootbox_enabled"))
    if legacy:
        boxes.append({
            "id": "classic", "name": "Classic LootBox", "price": str(amount(settings.get("lootbox_price", 0))),
            "theme_color": "#8c7dff", "preset": "epic", "prizes": await _describe_prizes(settings.get("lootbox_prizes") or [], rarity_names),
            "inventory": int(inventory.get("classic") or 0),
            "free_opens": await free_opens_available(user_id, "classic"),
        })
    return {
        "enabled": bool(boxes), "price": boxes[0]["price"] if boxes else "0.00",
        "free_opens": free_count, "prizes": boxes[0]["prizes"] if boxes else [],
        "boxes": boxes,
    }


async def _reserve_free_campaign(user_id: int, operation_id: str, box_id: str):
    already_reserved = await lootbox_free_claims().find_one({"user_id": int(user_id), "operation_id": operation_id})
    if already_reserved:
        return already_reserved.get("campaign_id")
    claims = await lootbox_free_claims().find({"user_id": int(user_id)}, {"campaign_id": 1}).to_list(length=10000)
    claimed_ids = [row.get("campaign_id") for row in claims if row.get("campaign_id") is not None]
    candidates = await lootbox_free_campaigns().find({
        "_id": {"$nin": claimed_ids},
        "$or": [{"box_id": str(box_id)}, {"box_id": {"$exists": False}}],
    }).sort("created_at", 1).limit(100).to_list(length=100)
    for campaign in candidates:
        campaign_id = campaign["_id"]
        claim_id = f"{campaign_id}:{int(user_id)}"
        try:
            await lootbox_free_claims().insert_one({
                "_id": claim_id, "campaign_id": campaign_id, "user_id": int(user_id),
                "operation_id": operation_id, "created_at": utcnow(),
            })
            return campaign_id
        except DuplicateKeyError:
            existing = await lootbox_free_claims().find_one({"_id": claim_id})
            if existing and existing.get("operation_id") == operation_id:
                return campaign_id
    return None


async def _prepare_rewards(op: dict) -> dict:
    payload = op.get("payload") or {}
    prepared = payload.get("prepared_reward")
    if prepared:
        return prepared
    prize = _choose_prize(payload.get("prizes") or [])
    selected_cards: list[int] = []
    for reward in prize.get("rewards") or []:
        if reward.get("type") != "cards":
            continue
        rarity_id, quantity = int(reward["rarity_id"]), int(reward["quantity"])
        ids = await characters().distinct("character_id", {"rarity_id": rarity_id})
        ids = [int(x) for x in ids]
        if len(ids) < quantity:
            raise ValueError(f"Not enough cards remain in rarity {rarity_id} to grant this prize")
        selected_cards.extend(secrets.SystemRandom().sample(ids, quantity))
    card_displays = []
    for character_id in selected_cards:
        card = await card_view(character_id)
        rarity = card.get("rarity") or {}
        card_displays.append({
            "character_id": int(card["character_id"]),
            "name": str(card.get("name") or "Unknown card"),
            "rarity": {key: rarity[key] for key in ("name", "emoji", "order") if key in rarity},
        })
    prepared = {"prize": prize, "card_ids": selected_cards, "cards": card_displays}
    await pending_ops().update_one({"_id": op["_id"]}, {"$set": {
        "payload.prepared_reward": prepared, "step": "reward_prepared", "updated_at": utcnow(),
    }})
    return prepared


async def _process_open(operation_id: str) -> dict:
    op = await pending_ops().find_one({"_id": operation_id})
    if not op:
        raise ValueError("LootBox operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"opened": True}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "LootBox opening failed")

    payload = op.get("payload") or {}
    user_id = int(payload["user_id"])
    if "charge" not in payload:
        campaign_id = await _reserve_free_campaign(user_id, operation_id, str(payload.get("box_id") or "classic"))
        use_free = campaign_id is not None
        inventory_free = False
        box_id = str(payload.get("box_id") or "classic")
        inventory_marker = f"lootbox-inventory:{operation_id}"
        if not use_free:
            inv_doc = await users().find_one({"user_id": user_id, "nova.lootbox_inventory_ops": inventory_marker}, {"_id": 1})
            inventory_free = bool(inv_doc)
            if not inventory_free:
                inventory_field = f"nova.lootbox_inventory.{box_id}"
                reserved = await users().update_one(
                    {"user_id": user_id, inventory_field: {"$gte": 1}, "nova.lootbox_inventory_ops": {"$ne": inventory_marker}},
                    {"$inc": {inventory_field: -1}, "$push": {"nova.lootbox_inventory_ops": {"$each": [inventory_marker], "$slice": -5000}}},
                )
                inventory_free = reserved.modified_count == 1
        use_free = use_free or inventory_free
        price = Decimal("0.00") if use_free else amount(payload["price"])
        await pending_ops().update_one({"_id": operation_id}, {"$set": {
            "payload.use_free": use_free,
            "payload.free_campaign_id": campaign_id,
            "payload.inventory_free": inventory_free,
            "payload.charge": str(price),
            "step": "free_reserved" if use_free else "pricing_fixed",
            "updated_at": utcnow(),
        }})
        payload.update({"use_free": use_free, "free_campaign_id": campaign_id, "inventory_free": inventory_free, "charge": str(price)})

    # Freeze the prize and all randomized card IDs before any currency/card write.
    try:
        prepared = await _prepare_rewards({"_id": operation_id, "payload": payload})
    except Exception as exc:
        if payload.get("free_campaign_id") is not None:
            await lootbox_free_claims().delete_one({
                "user_id": user_id, "campaign_id": payload["free_campaign_id"], "operation_id": operation_id,
            })
        await fail_operation(operation_id, str(exc))
        raise

    charge = amount(payload.get("charge", 0))
    if charge > 0 and op.get("step") not in {"paid", "rewarded", "complete"}:
        try:
            await apply_wallet_delta(user_id, f"{operation_id}:payment", -charge, require_available=True)
        except ValueError as exc:
            await fail_operation(operation_id, str(exc))
            raise
        await pending_ops().update_one({"_id": operation_id}, {"$set": {"step": "paid", "updated_at": utcnow()}})

    prize = prepared["prize"]
    card_ids = [int(x) for x in prepared.get("card_ids") or []]
    nova_reward = sum((amount(item.get("amount")) for item in prize.get("rewards", []) if item.get("type") == "nova"), Decimal("0.00"))

    if card_ids:
        marker = f"lootbox:{operation_id}"
        await users().update_one(
            {"user_id": user_id, "nova.lootbox_ops": {"$ne": marker}},
            [{"$set": {
                "harem": {"$concatArrays": [{"$ifNull": ["$harem", []]}, {"$literal": card_ids}]},
                "nova.lootbox_ops": {"$slice": [
                    {"$concatArrays": [{"$ifNull": ["$nova.lootbox_ops", []]}, {"$literal": [marker]}]}, -5000,
                ]},
            }}],
        )
        if not await users().find_one({"user_id": user_id, "nova.lootbox_ops": marker}, {"_id": 1}):
            raise RuntimeError("LootBox card reward could not be applied")

    if nova_reward > 0:
        await apply_wallet_delta(user_id, f"{operation_id}:nova", nova_reward)

    now = utcnow()
    if charge > 0:
        await add_recent_transaction(user_id, {
            "id": f"{operation_id}:cost", "type": "lootbox_open", "amount": str(charge), "at": now,
        }, f"recent:{operation_id}:cost")
    if nova_reward > 0:
        await add_recent_transaction(user_id, {
            "id": f"{operation_id}:reward", "type": "lootbox_reward", "amount": str(nova_reward), "at": now,
        }, f"recent:{operation_id}:reward")

    # Display data was materialized before wallet/card writes and persisted in
    # the operation snapshot, so a catalogue read failure can never leave a
    # paid opening permanently half-delivered.
    awarded_cards = prepared.get("cards") or []
    result = {
        "opened": True, "operation_id": operation_id, "free": bool(payload.get("use_free")),
        "cost": str(charge), "prize_name": prize.get("name", "Prize"),
        "nova_reward": str(nova_reward), "cards": awarded_cards,
        "box_id": payload.get("box_id", "classic"), "box_name": payload.get("box_name", "LootBox"),
        "theme_color": payload.get("theme_color", "#8c7dff"),
        "preset": payload.get("preset", "custom"),
    }
    await complete_operation(operation_id, result=result)
    await transaction_log("LootBox opened", {
        "Player": user_id, "LootBox": payload.get("box_name", "LootBox"), "Prize": prize.get("name", "Prize"), "Cost": fmt(charge),
        "NOVA reward": fmt(nova_reward), "Cards": ", ".join(f"#{x}" for x in card_ids) or "None",
        "Card count": len(card_ids), "Opening type": "FREE" if payload.get("use_free") else "PAID",
        "Operation": operation_id,
    }, event_id=operation_id)
    return result


async def open_lootbox(user_id: int, key: str, box_id: str | None = None) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    existing = await find_idempotent(user_id, key, "lootbox_open")
    if existing:
        return await _process_open(existing["operation_id"])
    settings = await get_settings()
    selected = None
    configured = settings.get("lootboxes") or []
    if configured:
        selected = next((box for box in configured if str(box.get("id")) == str(box_id or "")), None)
        if not selected or not selected.get("enabled"):
            raise ValueError("Select an available LootBox")
    elif settings.get("lootbox_enabled"):
        selected = {"id": "classic", "name": "Classic LootBox", "price": settings.get("lootbox_price", 0), "theme_color": "#8c7dff", "prizes": settings.get("lootbox_prizes") or [], "enabled": True}
    if not selected:
        raise ValueError("LootBox is currently unavailable")
    prizes = selected.get("prizes") or []
    if not prizes:
        raise ValueError("This LootBox has no configured prizes")
    payload = {
        "user_id": user_id, "box_id": str(selected["id"]), "box_name": str(selected.get("name") or "LootBox"),
        "theme_color": selected.get("theme_color") or "#8c7dff", "preset": str(selected.get("preset") or "custom"),
        "price": str(amount(selected.get("price", 0))), "prizes": prizes,
    }
    operation_id, _idem, _created = await begin_idempotent(user_id, key, "lootbox_open", payload)
    return await _process_open(operation_id)


async def recover_lootbox_ops() -> int:
    """Replay interrupted LootBox operations using their persisted prize snapshot."""
    rows = await pending_ops().find({"kind": "lootbox_open", "status": "pending"}).sort("updated_at", 1).limit(100).to_list(length=100)
    recovered = 0
    for row in rows:
        try:
            await _process_open(row["_id"])
            recovered += 1
        except ValueError:
            # Insufficient funds or a stale catalogue prize is a terminal state.
            continue
        except Exception:
            import logging
            logging.getLogger("nova.lootbox").exception("LootBox operation recovery failed: %s", row.get("_id"))
    return recovered


async def grant_named_free_open(created_by: int, box_id: str, target: str, key: str) -> dict:
    """Grant one selected box opening to a user or launch a box-specific all-player campaign."""
    from nova.core.db import users
    from pymongo.errors import DuplicateKeyError

    key = str(key or "").strip()
    if not 8 <= len(key) <= 128:
        raise ValueError("Invalid grant idempotency key")
    cfg = await get_settings()
    boxes = cfg.get("lootboxes") or []
    selected = next((item for item in boxes if str(item.get("id")) == str(box_id) and item.get("enabled")), None)
    if selected is None and not boxes and str(box_id) == "classic" and cfg.get("lootbox_enabled"):
        selected = {"id": "classic", "name": "Classic LootBox"}
    if selected is None:
        raise ValueError("Select an enabled LootBox before granting a free opening")

    target_value = str(target or "").strip().lower()
    now = utcnow()
    marker = f"lootbox-grant:{key}"
    if target_value == "all":
        campaign_id = f"free-{key}"
        duplicate = False
        try:
            await lootbox_free_campaigns().insert_one({
                "_id": campaign_id, "box_id": str(box_id), "created_by": int(created_by),
                "idempotency_key": key, "created_at": now,
            })
        except DuplicateKeyError:
            duplicate = True
        return {"status": "complete", "target": "all", "box_id": str(box_id), "campaign_id": campaign_id, "duplicate": duplicate, "created_at": now.isoformat()}

    if not target_value.isdigit() or int(target_value) <= 0:
        raise ValueError("Target must be a Telegram user ID or the word 'all'")
    user_id = int(target_value)
    if not await users().find_one({"user_id": user_id}, {"_id": 1}):
        raise ValueError("Target player was not found in the shared Game Bot database")
    field = f"nova.lootbox_inventory.{box_id}"
    updated = await users().update_one({"user_id": user_id, "nova.lootbox_grant_ops": {"$ne": marker}}, {
        "$inc": {field: 1}, "$push": {"nova.lootbox_grant_ops": {"$each": [marker], "$slice": -5000}},
    })
    if updated.modified_count != 1:
        existing = await users().find_one({"user_id": user_id, "nova.lootbox_grant_ops": marker}, {"_id": 1})
        if not existing:
            raise ValueError("Free LootBox opening could not be granted")
    return {"status": "complete", "target": user_id, "box_id": str(box_id), "quantity": 1, "duplicate": updated.modified_count == 0}

