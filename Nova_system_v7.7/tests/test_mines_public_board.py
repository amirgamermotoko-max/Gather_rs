from nova.core.mines import _public_game


def _game(status):
    return {
        "_id": "test-game-12345678",
        "user_id": 10,
        "mode": "classic",
        "total_cells": 16,
        "bomb_count": 5,
        "bombs": [1, 3, 8, 12, 15],
        "revealed_cells": [0, 2],
        "stake": "10.00",
        "house_edge_percent": 3,
        "status": status,
        "version": 1,
    }


def test_active_mines_never_exposes_bomb_positions():
    public = _public_game(_game("active"))
    assert public["bomb_cells"] is None
    assert public["safe_cells"] is None
    assert public["has_picks"] is True
    assert public["multiplier"] is not None
    assert public["cashout_amount"] is not None
    assert "bombs" not in public


def test_zero_pick_active_mines_hides_multiplier_and_cashout():
    row = _game("active")
    row["revealed_cells"] = []
    public = _public_game(row)
    assert public["has_picks"] is False
    assert public["multiplier"] is None
    assert public["cashout_amount"] is None
    assert public["can_cashout"] is False
    assert public["can_cancel"] is True


def test_finished_mines_reveals_complete_board():
    public = _public_game(_game("cashed_out"))
    assert public["bomb_cells"] == [1, 3, 8, 12, 15]
    assert public["safe_cells"] == [0, 2, 4, 5, 6, 7, 9, 10, 11, 13, 14]

