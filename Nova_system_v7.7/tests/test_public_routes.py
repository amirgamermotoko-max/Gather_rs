from pathlib import Path
from types import SimpleNamespace

import pytest

from nova.api.routes import public
import config


class FakeCharacters:
    def __init__(self, row):
        self.row = row

    async def find_one(self, query, projection=None):
        return self.row if self.row and query.get("character_id") == self.row.get("character_id") else None


@pytest.mark.asyncio
async def test_public_card_thumbnail_route_serves_saved_thumbnail(monkeypatch, tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_123.webp"
    file.write_bytes(b"fake-webp")

    monkeypatch.setattr(config, "GAME_MEDIA_STORAGE_DIR", media)
    monkeypatch.setattr(config, "NOVA_THUMBNAIL_DIR", thumbs)
    monkeypatch.setattr(public, "characters", lambda: FakeCharacters({
        "character_id": 123,
        "thumbnail_path": "thumbnails/card_123.webp",
    }))

    response = await public.card_thumbnail(123)

    assert Path(response.path) == file.resolve()
    assert response.media_type == "image/webp"


@pytest.mark.asyncio
async def test_mines_rules_fall_back_when_legacy_saved_settings_are_invalid(monkeypatch):
    async def bad_settings():
        return {
            "mines_min_bet": "not-a-number",
            "mines_max_bet": "0",
            "mines_house_edge_percent": "NaN",
            "mines_custom_min_bombs": "bad",
            "mines_custom_max_bombs": "0",
        }

    monkeypatch.setattr(public, "get_settings", bad_settings)
    result = await public.mines_settings(tg={"id": 1})

    assert float(result["min_bet"]) == config.DEFAULT_SETTINGS["mines_min_bet"]
    assert float(result["max_bet"]) == config.DEFAULT_SETTINGS["mines_max_bet"]
    assert result["custom_min_bombs"] == config.DEFAULT_SETTINGS["mines_custom_min_bombs"]
    assert result["custom_max_bombs"] == config.DEFAULT_SETTINGS["mines_custom_max_bombs"]
