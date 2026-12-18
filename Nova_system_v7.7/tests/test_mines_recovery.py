from decimal import Decimal
from types import SimpleNamespace

import pytest

from nova.core import mines


class FakeCollection:
    def __init__(self, row=None):
        self.row = dict(row or {})

    async def find_one(self, query, projection=None):
        if not self.row:
            return None
        for key, expected in query.items():
            if key == "status" and isinstance(expected, dict) and "$in" in expected:
                if self.row.get(key) not in expected["$in"]:
                    return None
            elif self.row.get(key) != expected:
                return None
        return dict(self.row)

    async def update_one(self, query, update):
        current = await self.find_one(query)
        if not current:
            return SimpleNamespace(modified_count=0)
        for key, value in (update.get("$set") or {}).items():
            self.row[key] = value
        for key in (update.get("$unset") or {}):
            self.row.pop(key, None)
        return SimpleNamespace(modified_count=1)


class FakeUsers:
    def __init__(self, charged):
        self.charged = charged

    async def find_one(self, query, projection=None):
        return {"_id": 42} if self.charged else None


@pytest.mark.asyncio
async def test_orphaned_paid_mines_start_is_resumed_without_second_debit(monkeypatch):
    game_id = "42:orphaned-start"
    row = {
        "_id": game_id, "user_id": 42, "active_user_id": 42,
        "mode": "bomb", "total_cells": 9, "bomb_count": 1,
        "stake": Decimal("10.00"), "house_edge_percent": Decimal("3.00"),
        "revealed_cells": [], "status": "starting", "bombs": [3],
    }
    games = FakeCollection(row)
    users = FakeUsers(charged=True)

    monkeypatch.setattr(mines, "mines_games", lambda: games)
    monkeypatch.setattr(mines, "users", lambda: users)
    monkeypatch.setattr(mines, "pending_ops", lambda: FakeCollection(None))

    result = await mines.active_mines_game(42)

    assert result["game_id"] == game_id
    assert result["status"] == "active"
    assert games.row["status"] == "active"
    assert games.row["recovered_without_journal"] is True


@pytest.mark.asyncio
async def test_orphaned_unpaid_mines_start_is_released(monkeypatch):
    game_id = "42:orphaned-unpaid-start"
    row = {
        "_id": game_id, "user_id": 42, "active_user_id": 42,
        "mode": "bomb", "total_cells": 9, "bomb_count": 1,
        "stake": Decimal("10.00"), "house_edge_percent": Decimal("3.00"),
        "revealed_cells": [], "status": "starting", "bombs": [3],
    }
    games = FakeCollection(row)

    monkeypatch.setattr(mines, "mines_games", lambda: games)
    monkeypatch.setattr(mines, "users", lambda: FakeUsers(charged=False))
    monkeypatch.setattr(mines, "pending_ops", lambda: FakeCollection(None))

    result = await mines.active_mines_game(42)

    assert result is None
    assert games.row["status"] == "failed"
    assert "active_user_id" not in games.row
