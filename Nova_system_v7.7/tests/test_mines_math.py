from decimal import Decimal
import pytest

from nova.core.mines_math import calculate_dynamic_edge, calculate_multiplier, calculate_payout


def test_standard_one_bomb_multiplier_matches_combinations_formula():
    # C(9,1) / C(8,1) * 0.97 = 1.09125, rounded to 4 decimals.
    assert calculate_multiplier(9, 1, 1, "3.00") == Decimal("1.0913")


def test_standard_four_by_four_multiplier():
    assert calculate_multiplier(16, 5, 1, "3.00") == Decimal("1.4109")


def test_custom_board_multiplier_and_zero_picks():
    assert calculate_multiplier(25, 5, 1, "3.00") == Decimal("1.2125")
    assert calculate_multiplier(25, 5, 0, "3.00") == Decimal("0.9700")


def test_multiplier_increases_with_safe_picks():
    one = calculate_multiplier(16, 5, 1, "3.00")
    two = calculate_multiplier(16, 5, 2, "3.00")
    assert two > one


def test_dynamic_house_edge_grows_with_safe_picks_and_multiplier():
    edge_zero = calculate_dynamic_edge(16, 5, 0, "6.00", "18.00")
    edge_one = calculate_dynamic_edge(16, 5, 1, "6.00", "18.00")
    edge_four = calculate_dynamic_edge(16, 5, 4, "6.00", "18.00")
    assert edge_zero == Decimal("6.00")
    assert edge_one > edge_zero
    assert edge_four >= edge_one
    assert edge_four <= Decimal("18.00")

    fixed_mult = calculate_multiplier(16, 5, 4, "6.00")
    dynamic_mult = calculate_multiplier(16, 5, 4, "6.00", max_edge_percent="18.00")
    assert dynamic_mult < fixed_mult


def test_multiplier_rejects_invalid_board_or_house_edge():
    with pytest.raises(ValueError):
        calculate_multiplier(9, 9, 0, "3.00")
    with pytest.raises(ValueError):
        calculate_multiplier(9, 1, 9, "3.00")
    with pytest.raises(ValueError):
        calculate_multiplier(9, 1, 1, "50.01")
    with pytest.raises(ValueError):
        calculate_multiplier(9, 1, 1, "3.001")


def test_payout_rounds_to_nova_cents():
    assert calculate_payout("10.00", "1.0913") == Decimal("10.91")

