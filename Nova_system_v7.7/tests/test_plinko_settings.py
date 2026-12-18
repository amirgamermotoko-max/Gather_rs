import asyncio

import pytest

from nova.core import settings as settings_module


class FakeSettingsCollection:
    def __init__(self):
        self.saved = None

    async def find_one(self, query):
        return self.saved

    async def update_one(self, query, update, upsert=False):
        self.saved = {"_id": "global", "values": update["$set"]["values"]}
        return type("Result", (), {"modified_count": 1})()


def test_control_panel_can_toggle_plinko_and_update_bet_rules(monkeypatch):
    collection = FakeSettingsCollection()
    monkeypatch.setattr(settings_module, "settings", lambda: collection)

    saved = asyncio.run(settings_module.update_settings({
        "plinko_enabled": False,
        "plinko_min_bet": "2.50",
        "plinko_max_bet": "750.00",
        "plinko_house_edge_percent": 4.25,
    }))

    assert saved["plinko_enabled"] is False
    assert saved["plinko_min_bet"] == 2.5
    assert saved["plinko_max_bet"] == 750.0
    assert saved["plinko_house_edge_percent"] == 4.25


def test_control_panel_rejects_asymmetric_plinko_table(monkeypatch):
    collection = FakeSettingsCollection()
    monkeypatch.setattr(settings_module, "settings", lambda: collection)
    table = [0.1] * 13
    table[0] = 0.2

    with pytest.raises(ValueError, match="symmetric"):
        asyncio.run(settings_module.update_settings({"plinko_low_multipliers": table}))


def test_control_panel_rejects_wrong_number_of_plinko_buckets(monkeypatch):
    collection = FakeSettingsCollection()
    monkeypatch.setattr(settings_module, "settings", lambda: collection)

    with pytest.raises(ValueError, match="exactly 13"):
        asyncio.run(settings_module.update_settings({"plinko_high_multipliers": [1.0] * 12}))
