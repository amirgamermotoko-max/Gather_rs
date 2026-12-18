"""Pure Mines odds, dynamic house edge, and payout calculations, independent of database code."""
from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from math import comb

MULTIPLIER_QUANTUM = Decimal("0.0001")
EDGE_QUANTUM = Decimal("0.01")
CENT = Decimal("0.01")


def _validated_edge(value, label: str = "House edge") -> Decimal:
    try:
        edge = Decimal(str(value))
        if not edge.is_finite() or edge < 0 or edge > 50 or edge.as_tuple().exponent < -2:
            raise ValueError(f"{label} must be between 0 and 50 with up to 2 decimals")
        return edge
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"Invalid Mines {label.lower()}") from exc


def calculate_dynamic_edge(
    total_cells: int,
    bomb_count: int,
    safe_picks: int,
    base_edge_percent,
    max_edge_percent=None,
) -> Decimal:
    """Return effective house edge (%) that smoothly scales with depth and fair odds."""
    total_cells, bomb_count, safe_picks = int(total_cells), int(bomb_count), int(safe_picks)
    if total_cells < 2 or not 1 <= bomb_count < total_cells:
        raise ValueError("Invalid Mines board configuration")
    safe_total = total_cells - bomb_count
    if not 0 <= safe_picks <= safe_total:
        raise ValueError("Safe picks exceed the number of safe cells")

    base_edge = _validated_edge(base_edge_percent, "House edge")
    if max_edge_percent is None or safe_picks == 0:
        return base_edge.quantize(EDGE_QUANTUM, rounding=ROUND_HALF_UP)

    max_edge = _validated_edge(max_edge_percent, "Dynamic max house edge")
    if max_edge <= base_edge:
        return base_edge.quantize(EDGE_QUANTUM, rounding=ROUND_HALF_UP)

    fair = Decimal(comb(total_cells, safe_picks)) / Decimal(comb(safe_total, safe_picks))
    progress_ratio = safe_picks / safe_total
    mult_factor = min(1.0, math.log10(max(1.0, float(fair))) / 3.0)
    blend = Decimal(str(round(min(1.0, 0.55 * progress_ratio + 0.45 * mult_factor), 4)))
    effective = base_edge + (max_edge - base_edge) * blend
    return effective.quantize(EDGE_QUANTUM, rounding=ROUND_HALF_UP)


def calculate_multiplier(
    total_cells: int,
    bomb_count: int,
    safe_picks: int,
    house_edge_percent,
    *,
    max_edge_percent=None,
) -> Decimal:
    """Return C(N,k) / C(N-m,k) multiplied by (1 - effective house edge)."""
    total_cells, bomb_count, safe_picks = int(total_cells), int(bomb_count), int(safe_picks)
    if total_cells < 2 or not 1 <= bomb_count < total_cells:
        raise ValueError("Invalid Mines board configuration")
    if not 0 <= safe_picks <= total_cells - bomb_count:
        raise ValueError("Safe picks exceed the number of safe cells")
    edge = calculate_dynamic_edge(
        total_cells, bomb_count, safe_picks, house_edge_percent, max_edge_percent
    )
    fair = Decimal(comb(total_cells, safe_picks)) / Decimal(comb(total_cells - bomb_count, safe_picks))
    return (fair * (Decimal("1") - edge / Decimal("100"))).quantize(
        MULTIPLIER_QUANTUM, rounding=ROUND_HALF_UP
    )


def calculate_payout(stake, multiplier) -> Decimal:
    try:
        value = Decimal(str(stake)) * Decimal(str(multiplier))
        if not value.is_finite() or value < 0:
            raise ValueError("Invalid Mines payout")
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid Mines payout") from exc
