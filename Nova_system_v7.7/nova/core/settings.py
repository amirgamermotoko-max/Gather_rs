from __future__ import annotations
import math
import logging
from copy import deepcopy
from decimal import Decimal
from nova.core.db import settings, rarities, characters
from nova.core.money import amount
import config

# New and core settings are injected here as well as in the shipped sample config.
# This keeps upgrades compatible with installations that preserve an older config.py,
# preventing "Unknown settings: slot_enabled..." or "Unknown settings: lootboxes" errors.
_REQUIRED_DEFAULT_SETTINGS = {
    "transfer_fee_percent": 0.0,
    "transfer_fee_cap": 5000.00,
    "min_transfer": 1.00,
    "marketplace_fee_percent": 2.0,
    "marketplace_fee_cap": 5000.00,
    "daily_claims": 5,
    "daily_reward_min": 1.00,
    "daily_reward_max": 10.00,
    "auction_fee_percent": 3.0,
    "auction_fee_cap": 5000.00,
    "auction_extension_minutes": 10,
    "auction_bid_steps": [
        {"min": 0.00, "max": 500.00, "step": 20.00},
        {"min": 500.00, "max": 2500.00, "step": 50.00},
        {"min": 2500.00, "max": 10000.00, "step": 100.00},
        {"min": 10000.00, "max": None, "step": 250.00},
    ],
    "lootbox_enabled": False,
    "lootbox_price": 50.00,
    "lootbox_prizes": [],
    "lootboxes": [],
    "nova_club_price_per_day": 100.00,
    "nova_club_plans": [
        {"days": 30, "price": str(amount(config.DEFAULT_SETTINGS.get("nova_club_price_per_day", 100)) * 30)}
    ],
    "nova_club_net_fee_percent": 3.0,
    "club_login_rewards": [{"type": "nova", "amount": "10.00"} for _ in range(30)],
    "cashback_enabled": True,
    "cashback_percent": 10.0,
    "cashback_min_withdraw": 100.00,
    "home_showcase_rarity_id": None,
    "mines_min_bet": 1.00,
    "mines_max_bet": 100000.00,
    "mines_house_edge_percent": 6.00,
    "mines_dynamic_edge_max_percent": 18.00,
    "mines_custom_min_bombs": 5,
    "mines_custom_max_bombs": 24,
    "plinko_enabled": True,
    "plinko_min_bet": 1.00,
    "plinko_max_bet": 100000.00,
    "plinko_house_edge_percent": 3.00,
    "plinko_low_multipliers": [0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.08, 1.00, 0.95, 0.90, 0.85, 0.80, 0.75],
    "plinko_medium_multipliers": [0.20, 0.35, 0.55, 0.85, 1.25, 1.85, 2.60, 1.85, 1.25, 0.85, 0.55, 0.35, 0.20],
    "plinko_high_multipliers": [0.00, 0.10, 0.25, 0.50, 1.00, 2.20, 5.00, 2.20, 1.00, 0.50, 0.25, 0.10, 0.00],
    "slot_enabled": True,
    "slot_min_bet": 1.00,
    "slot_max_bet": 10000.00,
    "slot_score_ranges": [
        {"min_score": 1, "max_score": 23, "multiplier": 0.00},
        {"min_score": 24, "max_score": 43, "multiplier": 0.50},
        {"min_score": 44, "max_score": 55, "multiplier": 1.25},
        {"min_score": 56, "max_score": 61, "multiplier": 2.00},
        {"min_score": 62, "max_score": 63, "multiplier": 4.00},
        {"min_score": 64, "max_score": 64, "multiplier": 10.00},
    ],
    "marketplace_allowed_rarities": [],
    "auction_allowed_rarities": [],
    "nova_price_min_usd": 0.0100,
    "nova_price_max_usd": 0.1500,
}

for _k, _v in _REQUIRED_DEFAULT_SETTINGS.items():
    config.DEFAULT_SETTINGS.setdefault(_k, deepcopy(_v))


def _finite_number(value, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a valid number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _decimal_max_2dp(value, name: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a valid number")
    number = _finite_number(value, name)
    try:
        raw_dec = Decimal(str(value).strip()) if isinstance(value, str) else Decimal(str(number))
    except Exception:
        raw_dec = Decimal(str(number))
    rounded_2 = Decimal(f"{number:.2f}")
    if raw_dec.as_tuple().exponent < -2:
        if abs(raw_dec - rounded_2) > Decimal("1e-7"):
            raise ValueError(f"{name} supports at most two decimal places")
        return rounded_2
    return raw_dec.quantize(Decimal("0.01"))


async def _normalize_prizes(value: list, valid_rarities: set[int], label: str = "LootBox") -> list[dict]:
    if not isinstance(value, list) or len(value) > 50:
        raise ValueError(f"{label} prize pool must be a list with at most 50 prizes")
    normalized_prizes = []
    chance_total = Decimal("0.00")
    for index, prize in enumerate(value):
        if not isinstance(prize, dict):
            raise ValueError(f"{label} prize {index + 1} must be an object")
        name = str(prize.get("name") or "").strip()[:80]
        if not name:
            raise ValueError(f"{label} prize {index + 1} needs a name")
        chance_decimal = _decimal_max_2dp(prize.get("chance"), f"Chance for {name}")
        if chance_decimal <= 0 or chance_decimal > 100:
            raise ValueError(f"Chance for {name} must be between 0.01 and 100 with up to 2 decimals")
        chance_total += chance_decimal
        rewards = prize.get("rewards")
        if not isinstance(rewards, list) or not 1 <= len(rewards) <= 10:
            raise ValueError(f"{name} must contain 1–10 reward items")
        normalized_rewards = []
        for reward_index, reward in enumerate(rewards):
            if not isinstance(reward, dict):
                raise ValueError(f"Reward {reward_index + 1} in {name} is invalid")
            kind = reward.get("type")
            if kind == "nova":
                nova_amount = amount(reward.get("amount"))
                if nova_amount <= 0:
                    raise ValueError(f"NOVA reward in {name} must be greater than zero")
                normalized_rewards.append({"type": "nova", "amount": str(nova_amount)})
            elif kind == "cards":
                try:
                    rarity_id = int(reward.get("rarity_id"))
                    quantity = int(reward.get("quantity", 1))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Card reward in {name} needs a rarity and quantity") from exc
                if rarity_id not in valid_rarities or not 1 <= quantity <= 10:
                    raise ValueError(f"Card reward in {name} has an invalid rarity or quantity")
                available = await characters().count_documents({"rarity_id": rarity_id})
                if available < quantity:
                    raise ValueError(f"Rarity {rarity_id} has fewer than {quantity} available cards")
                normalized_rewards.append({"type": "cards", "rarity_id": rarity_id, "quantity": quantity})
            else:
                raise ValueError(f"Reward type in {name} must be 'nova' or 'cards'")
        normalized_prizes.append({"name": name, "chance": float(chance_decimal), "rewards": normalized_rewards})
    if normalized_prizes and chance_total != Decimal("100.00"):
        raise ValueError(f"{label} prize chances must add up to 100.00% (currently {chance_total}%)")
    return normalized_prizes


def _normalize_legacy_slot_ranges(ranges: list[dict], jackpot_fallback: float = 10.0) -> list[dict]:
    if not ranges:
        return list(config.DEFAULT_SETTINGS["slot_score_ranges"])
    cleaned = [dict(item) for item in ranges]
    # Migrate older 0-indexed saved tables smoothly to 1–64.
    if int(cleaned[0].get("min_score", 1)) == 0:
        if int(cleaned[0].get("max_score", 0)) == 0:
            cleaned = cleaned[1:]
        if cleaned:
            cleaned[0]["min_score"] = 1
    if cleaned and max(int(item.get("max_score", 0)) for item in cleaned) == 63:
        cleaned.append({"min_score": 64, "max_score": 64, "multiplier": float(jackpot_fallback)})
    if cleaned and int(cleaned[-1].get("max_score", 0)) == 64 and int(cleaned[-1].get("min_score", 64)) < 64:
        jackpot_mult = float(cleaned[-1].get("multiplier", jackpot_fallback))
        cleaned[-1]["max_score"] = 63
        cleaned.append({"min_score": 64, "max_score": 64, "multiplier": jackpot_mult})
    return cleaned


async def get_settings() -> dict:
    doc = await settings().find_one({"_id": "global"}) or {}
    values = deepcopy(config.DEFAULT_SETTINGS)
    values.update(doc.get("values") or {})
    values["slot_score_ranges"] = _normalize_legacy_slot_ranges(
        values.get("slot_score_ranges") or [],
        float(values.get("slot_jackpot_multiplier", 10.0)),
    )
    return values


def mines_rules(values: dict | None = None) -> dict:
    """Return a validated Mines configuration, falling back on safe defaults.

    Older settings documents may predate Mines or contain values written by an
    earlier control-panel build. A malformed optional setting must not make the
    game page unavailable or produce an unplayable board.
    """
    values = values or config.DEFAULT_SETTINGS
    defaults = config.DEFAULT_SETTINGS
    try:
        minimum = amount(values.get("mines_min_bet", defaults["mines_min_bet"]))
        maximum = amount(values.get("mines_max_bet", defaults["mines_max_bet"]))
        edge = _finite_number(values.get("mines_house_edge_percent", defaults["mines_house_edge_percent"]), "mines_house_edge_percent")
        dynamic_max = _finite_number(
            values.get("mines_dynamic_edge_max_percent", defaults.get("mines_dynamic_edge_max_percent", 18.0)),
            "mines_dynamic_edge_max_percent",
        )
        min_bombs_raw = _finite_number(values.get("mines_custom_min_bombs", defaults["mines_custom_min_bombs"]), "mines_custom_min_bombs")
        max_bombs_raw = _finite_number(values.get("mines_custom_max_bombs", defaults["mines_custom_max_bombs"]), "mines_custom_max_bombs")
        if minimum <= 0 or maximum < minimum:
            raise ValueError("Mines bet range is invalid")
        if not 0 <= edge <= 50:
            raise ValueError("Mines house edge is invalid")
        if not 0 <= dynamic_max <= 50 or dynamic_max < edge:
            dynamic_max = max(edge, float(defaults.get("mines_dynamic_edge_max_percent", 18.0)))
            dynamic_max = min(50.0, dynamic_max)
        if not min_bombs_raw.is_integer() or not max_bombs_raw.is_integer():
            raise ValueError("Mines custom bomb limits must be integers")
        min_bombs, max_bombs = int(min_bombs_raw), int(max_bombs_raw)
        if not 1 <= min_bombs <= max_bombs <= 24:
            raise ValueError("Mines custom bomb range is invalid")
        return {
            "min_bet": minimum, "max_bet": maximum,
            "house_edge_percent": edge,
            "dynamic_edge_max_percent": dynamic_max,
            "custom_min_bombs": min_bombs, "custom_max_bombs": max_bombs,
        }
    except (ValueError, TypeError, OverflowError):
        logging.getLogger("nova.settings").exception("Invalid saved Mines settings; using safe defaults")
        return {
            "min_bet": amount(defaults["mines_min_bet"]),
            "max_bet": amount(defaults["mines_max_bet"]),
            "house_edge_percent": float(defaults["mines_house_edge_percent"]),
            "dynamic_edge_max_percent": float(defaults.get("mines_dynamic_edge_max_percent", 18.0)),
            "custom_min_bombs": int(defaults["mines_custom_min_bombs"]),
            "custom_max_bombs": int(defaults["mines_custom_max_bombs"]),
        }


async def update_settings(changes: dict) -> dict:
    if not isinstance(changes, dict) or not changes:
        raise ValueError("At least one setting must be supplied")
    for _k, _v in _REQUIRED_DEFAULT_SETTINGS.items():
        config.DEFAULT_SETTINGS.setdefault(_k, deepcopy(_v))
    allowed = set(config.DEFAULT_SETTINGS) | set(_REQUIRED_DEFAULT_SETTINGS)
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError("Unknown settings: " + ", ".join(sorted(unknown)))

    current = await get_settings()
    merged = {**current, **changes}

    for key, value in changes.items():
        if key == "home_showcase_rarity_id":
            if value in (None, "", "auto"):
                merged[key] = None
            else:
                try:
                    rid = int(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError("Home showcase rarity must be a valid rarity ID or Auto") from exc
                rarity_doc = await rarities().find_one({"rarity_id": rid}, {"_id": 1})
                if not rarity_doc:
                    raise ValueError(f"Unknown home showcase rarity ID: {rid}")
                merged[key] = rid
        elif key in {"mines_house_edge_percent", "mines_dynamic_edge_max_percent", "plinko_house_edge_percent"}:
            dec_val = _decimal_max_2dp(value, key)
            number = float(dec_val)
            if not 0 <= number <= 50:
                raise ValueError(f"{key} must be between 0 and 50 percent")
            merged[key] = number
        elif key.endswith("_percent"):
            number = float(_decimal_max_2dp(value, key)) if key == "nova_club_net_fee_percent" else _finite_number(value, key)
            if not 0 <= number <= 100:
                raise ValueError(f"{key} must be between 0 and 100")
            merged[key] = number
        elif key in {"nova_price_min_usd", "nova_price_max_usd"}:
            if isinstance(value, bool):
                raise ValueError(f"{key} must be a valid USD price")
            number = _finite_number(value, key)
            try:
                raw_dec = Decimal(str(value).strip()) if isinstance(value, str) else Decimal(str(number))
            except Exception:
                raw_dec = Decimal(str(number))
            rounded_4 = Decimal(f"{number:.4f}")
            if raw_dec.as_tuple().exponent < -4 and abs(raw_dec - rounded_4) > Decimal("1e-7"):
                raise ValueError(f"{key} supports at most 4 decimal places")
            if rounded_4 < Decimal("0.0001") or rounded_4 > Decimal("1000000.0000"):
                raise ValueError(f"{key} must be between 0.0001 and 1000000.0000 USD")
            merged[key] = float(rounded_4)
        elif key.endswith("_cap") or key in {
            "min_transfer", "daily_reward_min", "daily_reward_max", "lootbox_price",
            "mines_min_bet", "mines_max_bet", "plinko_min_bet", "plinko_max_bet",
            "nova_club_price_per_day", "cashback_min_withdraw", "slot_min_bet", "slot_max_bet",
        }:
            number = _finite_number(value, key)
            if number < 0:
                raise ValueError(f"{key} cannot be negative")
            # The currency has two decimal places; reject excess precision.
            merged[key] = float(amount(value))
        elif key in {"daily_claims", "auction_extension_minutes", "mines_custom_min_bombs", "mines_custom_max_bombs"}:
            number = _finite_number(value, key)
            if not number.is_integer() or number < 0:
                raise ValueError(f"{key} must be a non-negative integer")
            merged[key] = int(number)
        elif key in {"lootbox_enabled", "plinko_enabled", "slot_enabled", "cashback_enabled"}:
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false")
            merged[key] = value
        elif key in {"plinko_low_multipliers", "plinko_medium_multipliers", "plinko_high_multipliers"}:
            if not isinstance(value, list) or len(value) != 13:
                raise ValueError(f"{key} must contain exactly 13 bucket multipliers")
            normalized = []
            for index, item in enumerate(value):
                dec_item = _decimal_max_2dp(item, f"{key}[{index}]")
                number = float(dec_item)
                if number < 0 or number > 10000:
                    raise ValueError(f"{key}[{index}] must be between 0 and 10000")
                normalized.append(number)
            if normalized != list(reversed(normalized)):
                raise ValueError(f"{key} must be symmetric around the center bucket")
            if max(normalized) <= 0:
                raise ValueError(f"{key} must contain at least one positive multiplier")
            merged[key] = normalized
        elif key in {"lootbox_prizes"}:
            rarity_rows = await rarities().find({}, {"_id": 0, "rarity_id": 1}).to_list(length=500)
            valid_rarities = {int(row["rarity_id"]) for row in rarity_rows if row.get("rarity_id") is not None}
            merged[key] = await _normalize_prizes(value, valid_rarities, "LootBox")
        elif key == "lootboxes":
            if not isinstance(value, list) or len(value) > 30:
                raise ValueError("LootBoxes must be a list with at most 30 boxes")
            rarity_rows = await rarities().find({}, {"_id": 0, "rarity_id": 1}).to_list(length=500)
            valid_rarities = {int(row["rarity_id"]) for row in rarity_rows if row.get("rarity_id") is not None}
            normalized_boxes = []
            seen_ids = set()
            for index, box in enumerate(value):
                if not isinstance(box, dict):
                    raise ValueError(f"LootBox {index + 1} must be an object")
                import re
                box_id = str(box.get("id") or "").strip().lower()
                name = str(box.get("name") or "").strip()[:50]
                if not re.fullmatch(r"[a-z0-9_-]{2,32}", box_id) or box_id in seen_ids:
                    raise ValueError(f"LootBox {index + 1} needs a unique id (2–32 letters/numbers/_/-)")
                if not name:
                    raise ValueError(f"LootBox {index + 1} needs a name")
                price = amount(box.get("price", 0))
                if price < 0:
                    raise ValueError(f"LootBox {name} price cannot be negative")
                enabled = box.get("enabled", True)
                if not isinstance(enabled, bool):
                    raise ValueError(f"LootBox {name} enabled must be true or false")
                theme = str(box.get("theme_color") or "#8c7dff").strip()
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}", theme):
                    raise ValueError(f"LootBox {name} theme_color must be a six-digit hex color")
                preset = str(box.get("preset") or "custom").strip().lower()
                if preset not in {"epic", "legendary", "ultimate", "custom"}:
                    preset = "custom"
                prizes = await _normalize_prizes(box.get("prizes") or [], valid_rarities, name)
                if enabled and not prizes:
                    raise ValueError(f"Configure a 100% prize pool before enabling {name}")
                normalized_boxes.append({"id": box_id, "name": name, "price": str(price), "enabled": enabled, "theme_color": theme, "preset": preset, "prizes": prizes})
                seen_ids.add(box_id)
            merged[key] = normalized_boxes
            if "lootbox_enabled" not in changes and not merged.get("lootbox_prizes"):
                merged["lootbox_enabled"] = False
        elif key == "club_login_rewards":
            if not isinstance(value, list) or len(value) != 30:
                raise ValueError("Nova Club login rewards must contain exactly 30 day entries")
            rarity_rows = await rarities().find({}, {"_id": 0, "rarity_id": 1}).to_list(length=500)
            valid_rarities = {int(row["rarity_id"]) for row in rarity_rows if row.get("rarity_id") is not None}
            box_ids = {str(item.get("id")) for item in (merged.get("lootboxes") or [])}
            normalized_days = []
            for day, reward in enumerate(value, 1):
                if not isinstance(reward, dict):
                    raise ValueError(f"Login reward day {day} must be an object")
                kind = reward.get("type")
                if kind == "nova":
                    reward_amount = amount(reward.get("amount"))
                    if reward_amount <= 0:
                        raise ValueError(f"Login reward day {day} needs a positive NOVA amount")
                    normalized_days.append({"type": "nova", "amount": str(reward_amount)})
                elif kind == "cards":
                    rarity_id = int(reward.get("rarity_id", -1))
                    if rarity_id not in valid_rarities or await characters().count_documents({"rarity_id": rarity_id}) < 1:
                        raise ValueError(f"Login reward day {day} has an unavailable rarity")
                    normalized_days.append({"type": "cards", "rarity_id": rarity_id})
                elif kind == "lootbox":
                    box_id = str(reward.get("box_id") or "")
                    if box_id not in box_ids:
                        raise ValueError(f"Login reward day {day} refers to an unknown LootBox id")
                    normalized_days.append({"type": "lootbox", "box_id": box_id})
                else:
                    raise ValueError(f"Login reward day {day} type must be nova, cards, or lootbox")
            merged[key] = normalized_days
        elif key in {"marketplace_allowed_rarities", "auction_allowed_rarities"}:
            if not isinstance(value, list) or len(value) > 200:
                raise ValueError(f"{key} must be a list of rarity IDs")
            rarity_rows = await rarities().find({}, {"_id": 0, "rarity_id": 1}).to_list(length=500)
            valid_rarities = {int(row["rarity_id"]) for row in rarity_rows if row.get("rarity_id") is not None}
            try:
                normalized_ids = sorted(set(int(x) for x in value))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{key} contains an invalid rarity ID") from exc
            if set(normalized_ids) - valid_rarities:
                raise ValueError(f"{key} contains an unknown rarity ID")
            merged[key] = normalized_ids
        elif key == "nova_club_plans":
            if not isinstance(value, list) or not 1 <= len(value) <= 12:
                raise ValueError("Nova Club needs 1–12 subscription plans")
            plans, seen_days = [], set()
            for index, item in enumerate(value):
                if not isinstance(item, dict):
                    raise ValueError(f"Nova Club plan {index + 1} is invalid")
                try:
                    days = int(item.get("days"))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Nova Club plan {index + 1} needs a whole number of days") from exc
                price = amount(item.get("price", 0))
                if not 1 <= days <= 365 or price <= 0 or days in seen_days:
                    raise ValueError("Nova Club plans need unique durations (1–365 days) and positive prices")
                seen_days.add(days)
                plans.append({"days": days, "price": str(price)})
            merged[key] = sorted(plans, key=lambda plan: plan["days"])
        elif key == "slot_score_ranges":
            if not isinstance(value, list) or not 1 <= len(value) <= 64:
                raise ValueError("Slot score ranges must contain 1–64 ranges")
            normalized_ranges = []
            expected = 1
            for index, item in enumerate(value):
                if not isinstance(item, dict):
                    raise ValueError("Each Slot score range must be an object")
                low_raw = _finite_number(item.get("min_score"), f"slot_score_ranges[{index}].min_score")
                high_raw = _finite_number(item.get("max_score"), f"slot_score_ranges[{index}].max_score")
                if not low_raw.is_integer() or not high_raw.is_integer():
                    raise ValueError("Slot score boundaries must be whole numbers")
                low, high = int(low_raw), int(high_raw)
                mult_dec = _decimal_max_2dp(item.get("multiplier"), f"slot_score_ranges[{index}].multiplier")
                multiplier = float(mult_dec)
                if low != expected or high < low or high > 64:
                    raise ValueError("Slot ranges must cover scores 1–64 contiguously with no gaps or overlaps")
                if multiplier < 0 or multiplier > 10:
                    raise ValueError("Slot multipliers must be between 0 and 10")
                normalized_ranges.append({"min_score": low, "max_score": high, "multiplier": multiplier})
                expected = high + 1
            if expected == 64:
                normalized_ranges.append({"min_score": 64, "max_score": 64, "multiplier": 10.0})
                expected = 65
            if expected != 65:
                raise ValueError("Slot score ranges must cover all values from 1 through 64")
            if not any(item["min_score"] == 64 and item["max_score"] == 64 for item in normalized_ranges):
                raise ValueError("Score 64 must be its own dedicated 777 jackpot band (64–64)")
            merged[key] = normalized_ranges

    if _finite_number(merged["daily_reward_min"], "daily_reward_min") > _finite_number(merged["daily_reward_max"], "daily_reward_max"):
        raise ValueError("Daily reward minimum cannot exceed maximum")
    if int(merged["daily_claims"]) < 1 or int(merged["daily_claims"]) > 100:
        raise ValueError("Daily claims must be between 1 and 100")
    if _finite_number(merged["auction_extension_minutes"], "auction_extension_minutes") > 120:
        raise ValueError("Auction extension cannot exceed 120 minutes")

    if amount(merged["lootbox_price"]) < 0:
        raise ValueError("LootBox price cannot be negative")
    if amount(merged["mines_min_bet"]) <= 0:
        raise ValueError("Mines minimum bet must be greater than zero")
    if amount(merged["mines_max_bet"]) < amount(merged["mines_min_bet"]):
        raise ValueError("Mines maximum bet cannot be lower than the minimum bet")
    if float(merged.get("mines_dynamic_edge_max_percent", merged["mines_house_edge_percent"])) < float(merged["mines_house_edge_percent"]):
        raise ValueError("Mines dynamic max house edge cannot be lower than the base house edge")
    custom_min = int(merged["mines_custom_min_bombs"])
    custom_max = int(merged["mines_custom_max_bombs"])
    if custom_min < 1 or custom_max > 24 or custom_min > custom_max:
        raise ValueError("Custom Mines bombs must be between 1 and 24, with minimum not exceeding maximum")
    if amount(merged["plinko_min_bet"]) <= 0:
        raise ValueError("Plinko minimum bet must be greater than zero")
    if amount(merged["plinko_max_bet"]) < amount(merged["plinko_min_bet"]):
        raise ValueError("Plinko maximum bet cannot be lower than the minimum bet")

    # Validate legacy single-LootBox prize pool only when legacy fields themselves are edited.
    if ("lootbox_enabled" in changes or "lootbox_prizes" in changes) and merged.get("lootbox_enabled") and not merged.get("lootbox_prizes"):
        raise ValueError("Configure a LootBox prize pool totalling 100% before enabling it")

    if amount(merged["nova_club_price_per_day"]) < 0:
        raise ValueError("Nova Club legacy price per day cannot be negative")
    if not isinstance(merged.get("nova_club_plans"), list) or not merged["nova_club_plans"]:
        raise ValueError("At least one Nova Club subscription plan is required")
    if amount(merged["cashback_min_withdraw"]) < 0:
        raise ValueError("Cashback minimum withdrawal cannot be negative")
    if amount(merged["slot_min_bet"]) <= 0 or amount(merged["slot_max_bet"]) < amount(merged["slot_min_bet"]):
        raise ValueError("Slot bet range is invalid")
    if float(merged.get("nova_price_min_usd", 0.01)) <= 0 or float(merged.get("nova_price_max_usd", 0.15)) < float(merged.get("nova_price_min_usd", 0.01)):
        raise ValueError("Nova simulated USD maximum price cannot be lower than minimum price")
    if merged.get("slot_enabled") and not merged.get("slot_score_ranges"):
        raise ValueError("Configure Slot score ranges before enabling the game")
    if merged.get("lootboxes"):
        enabled_boxes = [box for box in merged["lootboxes"] if box.get("enabled")]
        if any(not box.get("prizes") for box in enabled_boxes):
            raise ValueError("Every enabled LootBox needs a prize pool totalling 100%")

    if "auction_bid_steps" in changes:
        steps = changes["auction_bid_steps"]
        if not isinstance(steps, list) or not steps:
            raise ValueError("At least one bid increment range is required")
        normalized = []
        for index, item in enumerate(steps):
            if not isinstance(item, dict) or not {"min", "step"}.issubset(item):
                raise ValueError("Each bid range must include min and step")
            low = _finite_number(item["min"], f"auction_bid_steps[{index}].min")
            high = None if item.get("max") is None else _finite_number(item["max"], f"auction_bid_steps[{index}].max")
            step = _finite_number(item["step"], f"auction_bid_steps[{index}].step")
            if low < 0 or step <= 0 or (high is not None and high <= low):
                raise ValueError("Each bid range needs a non-negative minimum, a higher maximum, and a positive increment")
            normalized.append({"min": float(amount(low)), "max": None if high is None else float(amount(high)), "step": float(amount(step))})
        normalized.sort(key=lambda x: x["min"])
        if abs(normalized[0]["min"]) > 0.000001:
            raise ValueError("Bid increment ranges must start at 0")
        previous_max = None
        for index, item in enumerate(normalized):
            low, high = item["min"], item["max"]
            if index and (previous_max is None or abs(low - previous_max) > 0.000001):
                raise ValueError("Bid increment ranges must be contiguous and non-overlapping")
            if high is None and index != len(normalized) - 1:
                raise ValueError("Only the final bid range may have no maximum")
            previous_max = high
        if normalized[-1]["max"] is not None:
            raise ValueError("The final bid range must have an open-ended maximum")
        merged["auction_bid_steps"] = normalized

    await settings().update_one({"_id": "global"}, {"$set": {"values": merged}}, upsert=True)
    return merged
