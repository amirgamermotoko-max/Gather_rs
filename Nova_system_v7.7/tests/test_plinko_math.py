from decimal import Decimal
from math import comb

import pytest

from nova.core.plinko_math import (
    ROWS, calculate_payout, effective_multipliers, plinko_rules,
)


def test_each_risk_profile_obeys_configured_house_edge():
    settings = {"plinko_house_edge_percent": 3.0}
    expected_rtp = Decimal("0.97")
    for risk in ("low", "medium", "high"):
        multipliers = effective_multipliers(settings, risk)
        weighted = sum(
            Decimal(comb(ROWS, index)) * value
            for index, value in enumerate(multipliers)
        ) / Decimal(2 ** ROWS)
        assert abs(weighted - expected_rtp) <= Decimal("0.0001")


def test_plinko_tables_are_symmetric_and_have_thirteen_buckets():
    settings = {"plinko_house_edge_percent": 4.5}
    for risk in ("low", "medium", "high"):
        multipliers = effective_multipliers(settings, risk)
        assert len(multipliers) == 13
        assert multipliers == list(reversed(multipliers))


def test_plinko_payout_uses_two_decimal_rounding():
    assert calculate_payout("10.00", "1.2345") == Decimal("12.35")
    assert calculate_payout("10.00", "0") == Decimal("0.00")


def test_unknown_risk_is_rejected():
    with pytest.raises(ValueError):
        effective_multipliers({}, "extreme")


def test_runtime_rules_fall_back_cleanly_when_saved_edge_is_malformed():
    rules = plinko_rules({"plinko_house_edge_percent": "not-a-number"})
    assert rules["house_edge_percent"] == Decimal("3")
    assert len(rules["multipliers"]["medium"]) == 13


def test_plinko_enable_flag_requires_a_boolean_true():
    assert plinko_rules({"plinko_enabled": "false"})["enabled"] is False
    assert plinko_rules({"plinko_enabled": True})["enabled"] is True


def test_runtime_rules_fall_back_when_legacy_multiplier_is_out_of_range():
    settings = {
        "plinko_low_multipliers": [10001] * 13,
        "plinko_house_edge_percent": 3,
    }
    rules = plinko_rules(settings)
    assert rules["multipliers"]["low"] == effective_multipliers({}, "low")
