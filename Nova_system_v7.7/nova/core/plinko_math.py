"""Pure Plinko probability and payout calculations."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from math import comb

from nova.core.money import amount

ROWS = 12
BUCKETS = ROWS + 1
MULTIPLIER_QUANTUM = Decimal("0.0001")
CENT = Decimal("0.01")

DEFAULT_TABLES = {
    "low": [0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.08, 1.00, 0.95, 0.90, 0.85, 0.80, 0.75],
    "medium": [0.20, 0.35, 0.55, 0.85, 1.25, 1.85, 2.60, 1.85, 1.25, 0.85, 0.55, 0.35, 0.20],
    "high": [0.00, 0.10, 0.25, 0.50, 1.00, 2.20, 5.00, 2.20, 1.00, 0.50, 0.25, 0.10, 0.00],
}
SETTING_KEYS = {
    "low": "plinko_low_multipliers",
    "medium": "plinko_medium_multipliers",
    "high": "plinko_high_multipliers",
}


def _edge(value) -> Decimal:
    try:
        edge = Decimal(str(value))
        if not edge.is_finite() or not Decimal("0") <= edge <= Decimal("50"):
            raise ValueError
        return edge
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Plinko house edge must be between 0 and 50 percent") from exc


def _base_table(values, risk: str) -> list[Decimal]:
    raw = values.get(SETTING_KEYS[risk], DEFAULT_TABLES[risk])
    if not isinstance(raw, list) or len(raw) != BUCKETS:
        raw = DEFAULT_TABLES[risk]
    result: list[Decimal] = []
    try:
        for value in raw:
            number = Decimal(str(value))
            if not number.is_finite() or number < 0 or number > Decimal("10000"):
                raise ValueError
            result.append(number)
    except (InvalidOperation, TypeError, ValueError):
        return [Decimal(str(x)) for x in DEFAULT_TABLES[risk]]
    if result != list(reversed(result)) or max(result) <= 0:
        return [Decimal(str(x)) for x in DEFAULT_TABLES[risk]]
    return result


def effective_multipliers(values, risk: str) -> list[Decimal]:
    """Scale the owner's relative payout table to the configured RTP.

    Each of the 13 buckets is reached with its binomial probability for 12
    independent left/right deflections. Normalizing the weighted mean to
    (1 - house edge) makes risk profiles change variance, not the configured
    long-run return.
    """
    if risk not in SETTING_KEYS:
        raise ValueError("Choose low, medium, or high risk")
    edge = _edge(values.get("plinko_house_edge_percent", 3))
    table = _base_table(values, risk)
    weighted = sum(
        (Decimal(comb(ROWS, index)) * multiplier for index, multiplier in enumerate(table)),
        Decimal("0"),
    )
    average = weighted / Decimal(2 ** ROWS)
    if average <= 0:
        raise ValueError("Plinko multiplier table must contain a positive value")
    target_rtp = Decimal("1") - edge / Decimal("100")
    scale = target_rtp / average
    return [(x * scale).quantize(MULTIPLIER_QUANTUM, rounding=ROUND_HALF_UP) for x in table]


def plinko_rules(values: dict) -> dict:
    """Return runtime rules with safe defaults for old/malformed settings."""
    import config

    values = values if isinstance(values, dict) else {}
    normalized = dict(values)
    try:
        minimum = amount(values.get("plinko_min_bet", config.DEFAULT_SETTINGS["plinko_min_bet"]))
        maximum = amount(values.get("plinko_max_bet", config.DEFAULT_SETTINGS["plinko_max_bet"]))
        edge = _edge(values.get("plinko_house_edge_percent", config.DEFAULT_SETTINGS["plinko_house_edge_percent"]))
        if minimum <= 0 or maximum < minimum:
            raise ValueError
    except (ValueError, TypeError, InvalidOperation):
        minimum = amount(config.DEFAULT_SETTINGS["plinko_min_bet"])
        maximum = amount(config.DEFAULT_SETTINGS["plinko_max_bet"])
        edge = _edge(config.DEFAULT_SETTINGS["plinko_house_edge_percent"])
    # Use the validated edge below as well. Without this copy, a malformed
    # legacy setting could pass the fallback above but fail during RTP scaling.
    normalized["plinko_house_edge_percent"] = edge
    return {
        "enabled": values.get("plinko_enabled", config.DEFAULT_SETTINGS["plinko_enabled"]) is True,
        "min_bet": minimum,
        "max_bet": maximum,
        "house_edge_percent": edge,
        "rows": ROWS,
        "multipliers": {
            risk: effective_multipliers(normalized, risk) for risk in ("low", "medium", "high")
        },
    }


def calculate_payout(stake, multiplier) -> Decimal:
    try:
        value = amount(stake) * Decimal(str(multiplier))
        if not value.is_finite() or value < 0:
            raise ValueError
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid Plinko payout") from exc
