from decimal import Decimal
import pytest

import config
from nova.core.leaderboard import LEADERBOARD_LIMIT
from nova.core.slot import _outcome_from_score, _multiplier
from nova.core.settings import _normalize_legacy_slot_ranges


def test_v6_config_defaults_and_blank_secrets():
    assert config.BOT_TOKEN == ""
    assert config.MONGO_URI == ""
    assert int(config.OWNER_ID) == 8777425793
    assert config.MAIN_BOT_URL == "https://t.me/Gather_Waifu_bot"
    assert config.MAIN_GROUP_URL == "https://t.me/Character_Gather_group"
    assert config.UPDATES_CHANNEL_URL == "https://t.me/Character_Gather_News"
    assert config.DEFAULT_SETTINGS["home_showcase_rarity_id"] is None
    assert float(config.DEFAULT_SETTINGS["mines_house_edge_percent"]) == 6.0
    assert float(config.DEFAULT_SETTINGS["mines_dynamic_edge_max_percent"]) == 18.0


def test_leaderboard_limit_upgraded_to_top_20():
    assert LEADERBOARD_LIMIT == 20


def test_slot_scores_1_to_64_mapping():
    assert _outcome_from_score(1) == ["BAR", "BAR", "BAR"]
    assert _outcome_from_score(31) == ["🍋", "7️⃣", "🍇"]
    assert _outcome_from_score(64) == ["7️⃣", "7️⃣", "7️⃣"]
    with pytest.raises(ValueError):
        _outcome_from_score(0)
    with pytest.raises(ValueError):
        _outcome_from_score(65)


def test_slot_multiplier_for_scores_1_to_64():
    ranges = config.DEFAULT_SETTINGS["slot_score_ranges"]
    assert ranges[0]["min_score"] == 1
    assert ranges[-1]["min_score"] == 64
    assert ranges[-1]["max_score"] == 64
    assert _multiplier(64, ranges) == Decimal("10.00")
    assert _multiplier(1, ranges) == Decimal("0.00")


def test_legacy_slot_ranges_normalize_to_1_64():
    legacy = [
        {"min_score": 0, "max_score": 30, "multiplier": 0.0},
        {"min_score": 31, "max_score": 63, "multiplier": 2.0},
    ]
    normalized = _normalize_legacy_slot_ranges(legacy, jackpot_fallback=10.0)
    assert normalized[0]["min_score"] == 1
    assert normalized[-1] == {"min_score": 64, "max_score": 64, "multiplier": 10.0}


@pytest.mark.asyncio
async def test_control_panel_slot_and_lootbox_save_with_legacy_lootbox_enabled(monkeypatch):
    from nova.core import settings as settings_module

    class FakeCollection:
        def __init__(self):
            self.doc = {"_id": "global", "values": {"lootbox_enabled": True, "lootbox_prizes": []}}

        async def find_one(self, _query, *_args, **_kwargs):
            return self.doc

        async def update_one(self, _query, update, upsert=False):
            self.doc = {"_id": "global", "values": update["$set"]["values"]}

    class FakeCursor:
        def __init__(self, rows):
            self._rows = rows

        async def to_list(self, length=None):
            return list(self._rows)

    class FakeRarities:
        def find(self, *_args, **_kwargs):
            return FakeCursor([{"rarity_id": 7, "name": "Cosmic"}])

    class FakeCharacters:
        async def count_documents(self, query):
            return 5 if query.get("rarity_id") == 7 else 0

    col = FakeCollection()
    monkeypatch.setattr(settings_module, "settings", lambda: col)
    monkeypatch.setattr(settings_module, "rarities", lambda: FakeRarities())
    monkeypatch.setattr(settings_module, "characters", lambda: FakeCharacters())

    # 1. Updating Slot settings must succeed even if DB had legacy lootbox_enabled=True & empty lootbox_prizes
    saved_slot = await settings_module.update_settings({
        "slot_enabled": True,
        "slot_min_bet": "1.00",
        "slot_max_bet": "5000.00",
        "slot_score_ranges": [
            {"min_score": 1, "max_score": 30, "multiplier": 0.0},
            {"min_score": 31, "max_score": 63, "multiplier": 1.2500000000000002},
            {"min_score": 64, "max_score": 64, "multiplier": 10.0},
        ],
    })
    assert saved_slot["slot_score_ranges"][1]["multiplier"] == 1.25
    assert saved_slot["slot_score_ranges"][-1]["min_score"] == 64

    # 2. Saving LootBox catalogue with nova + card rewards must succeed & normalize precision
    saved_lb = await settings_module.update_settings({
        "lootboxes": [{
            "id": "epic-1001",
            "name": "Epic Vault",
            "price": "50.00",
            "preset": "epic",
            "theme_color": "#8c52ff",
            "enabled": True,
            "prizes": [
                {"name": "NOVA Drop", "chance": 66.66000000000001, "rewards": [{"type": "nova", "amount": "25.00"}]},
                {"name": "Cosmic Card", "chance": 33.34, "rewards": [{"type": "cards", "rarity_id": 7, "quantity": 1}]},
            ],
        }],
    })
    assert len(saved_lb["lootboxes"]) == 1
    assert saved_lb["lootboxes"][0]["enabled"] is True
    assert saved_lb["lootbox_enabled"] is False


@pytest.mark.asyncio
async def test_v7_required_fallback_keys_and_nova_price_bounds(monkeypatch):
    from nova.core import settings as settings_module
    from nova.core import nova_price

    class FakeCol:
        def __init__(self):
            self.docs = {}
            self.database = {"nova_price_history": self}

        async def find_one(self, query, *_args, **_kwargs):
            return self.docs.get(query.get("_id"))

        async def update_one(self, query, update, upsert=False):
            key = query.get("_id")
            cur = dict(self.docs.get(key) or {"_id": key})
            cur.update(update.get("$set") or {})
            self.docs[key] = cur

    col = FakeCol()
    # Even if an older config.py lacked slot_* / lootboxes / nova_price_* keys, update_settings must accept them
    monkeypatch.setattr(settings_module, "settings", lambda: col)
    monkeypatch.setattr(nova_price, "settings_col", lambda: col)
    monkeypatch.setitem(config.DEFAULT_SETTINGS, "slot_enabled", True)

    saved = await settings_module.update_settings({
        "slot_enabled": False,
        "slot_min_bet": "2.00",
        "slot_max_bet": "100.00",
        "nova_price_min_usd": 0.025,
        "nova_price_max_usd": 0.095,
    })
    assert saved["slot_enabled"] is False
    assert float(saved["nova_price_min_usd"]) == 0.025
    assert float(saved["nova_price_max_usd"]) == 0.095

    series = await nova_price.get_nova_price_series("4h")
    assert series["symbol"] == "NOVA"
    assert series["quote"] == "USD"
    assert len(series["points"]) == 120
    assert all(0.025 <= pt["price"] <= 0.095 for pt in series["points"])


def test_v7_hmac_avatar_token_roundtrip():
    from urllib.parse import parse_qs, urlparse
    from nova.core.security import sign_avatar_url, verify_avatar_token

    url = sign_avatar_url(8777425793, ttl_seconds=60)
    qs = parse_qs(urlparse(url).query)
    exp = int(qs["exp"][0])
    sig = qs["sig"][0]
    assert verify_avatar_token(8777425793, exp, sig) is True
    assert verify_avatar_token(123456, exp, sig) is False
    assert verify_avatar_token(8777425793, 1, sig) is False
