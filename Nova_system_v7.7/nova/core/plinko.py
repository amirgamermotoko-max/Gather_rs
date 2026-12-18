"""Server-side Plinko game with idempotent NOVA settlement."""
from __future__ import annotations

import logging
import secrets

from nova.core.db import pending_ops
from nova.core.logging import transaction_log
from nova.core.money import amount, fmt
from nova.core.operations import (
    begin_idempotent, complete_operation, fail_operation, find_idempotent,
    operation_result, update_operation,
)
from nova.core.plinko_math import ROWS, calculate_payout, plinko_rules
from nova.core.security import require_active
from nova.core.settings import get_settings
from nova.core.time import utcnow
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.club import credit_cashback


async def _prepare_outcome(operation_id: str, op: dict) -> dict:
    payload = op.get("payload") or {}
    outcome = payload.get("outcome")
    if outcome:
        return outcome

    risk = str(payload.get("risk") or "medium")
    table_values = payload.get("multipliers")
    if isinstance(table_values, list) and len(table_values) == ROWS + 1:
        from decimal import Decimal
        table = [Decimal(str(value)) for value in table_values]
    else:
        # Compatibility path for a pending journal created by an earlier build.
        settings = await get_settings()
        rules = plinko_rules(settings)
        table = rules["multipliers"][risk]
    path = [secrets.randbelow(2) for _ in range(ROWS)]
    slot = sum(path)
    multiplier = table[slot]
    payout = calculate_payout(payload["stake"], multiplier)
    candidate = {
        "path": path,
        "slot": slot,
        "multiplier": str(multiplier),
        "payout": str(payout),
        "rows": ROWS,
    }
    # If a player double-taps or two workers recover the same journal at once,
    # only one server-generated path wins the atomic "outcome absent" update.
    await pending_ops().update_one(
        {"_id": operation_id, "payload.outcome": {"$exists": False}, "status": "pending"},
        {"$set": {"payload.outcome": candidate, "step": "outcome_prepared", "updated_at": utcnow()}},
    )
    latest = await pending_ops().find_one({"_id": operation_id}) or op
    saved = (latest.get("payload") or {}).get("outcome")
    if not saved:
        raise RuntimeError("Plinko outcome could not be prepared")
    return saved


async def _process_drop(operation_id: str) -> dict:
    op = await operation_result(operation_id)
    if not op:
        raise ValueError("Plinko operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"status": "complete"}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Plinko drop failed")

    payload = op.get("payload") or {}
    user_id = int(payload["user_id"])
    stake = amount(payload["stake"])
    outcome = await _prepare_outcome(operation_id, op)
    payout = amount(outcome["payout"])

    try:
        await apply_wallet_delta(user_id, f"plinko:{operation_id}:stake", -stake, require_available=True)
    except ValueError as exc:
        await fail_operation(operation_id, str(exc))
        raise

    await update_operation(operation_id, step="stake_paid")
    if payout > 0:
        await apply_wallet_delta(user_id, f"plinko:{operation_id}:payout", payout)
    loss = max(amount("0"), stake - payout)
    cashback = await credit_cashback(user_id, loss, operation_id)
    await update_operation(operation_id, step="settled")

    now = utcnow()
    net = payout - stake
    await add_recent_transaction(
        user_id,
        {
            "id": f"plinko:{operation_id}:round",
            "type": "plinko_round",
            "result": "win" if net > 0 else ("loss" if net < 0 else "push"),
            "amount": str(abs(net)),
            "net": str(net),
            "stake": str(stake),
            "payout": str(payout),
            "multiplier": str(outcome["multiplier"]),
            "risk": payload["risk"],
            "slot": int(outcome["slot"]),
            "at": now,
        },
        f"recent:plinko:{operation_id}:round",
    )

    result = {
        "game_id": operation_id,
        "status": "complete",
        "risk": payload["risk"],
        "stake": str(stake),
        "path": [int(x) for x in outcome["path"]],
        "slot": int(outcome["slot"]),
        "multiplier": str(outcome["multiplier"]),
        "payout": str(payout),
        "net": str(payout - stake),
        "cashback_credited": str(cashback),
        "rows": int(outcome.get("rows") or ROWS),
    }
    await complete_operation(operation_id, result=result)
    await transaction_log("Plinko drop", {
        "Player": user_id, "Game": operation_id, "Risk": payload["risk"].title(),
        "Stake": fmt(stake), "Slot": int(outcome["slot"]),
        "Multiplier": f'{outcome["multiplier"]}×', "Payout": fmt(payout),
        "Net result": fmt(payout - stake), "Cashback": fmt(cashback), "Outcome": "WIN" if payout > stake else "NO PROFIT",
        "Rows": int(outcome.get("rows") or ROWS), "Operation": operation_id,
    }, event_id=operation_id)
    return result


async def drop_plinko(user_id: int, risk: str, stake_value, key: str) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    risk = str(risk or "").lower()
    if risk not in {"low", "medium", "high"}:
        raise ValueError("Choose low, medium, or high risk")

    existing = await find_idempotent(user_id, key, "plinko_drop")
    if existing:
        return await _process_drop(existing["operation_id"])

    settings = await get_settings()
    rules = plinko_rules(settings)
    if not rules["enabled"]:
        raise ValueError("Plinko is currently unavailable")
    stake = amount(stake_value)
    if stake < rules["min_bet"] or stake > rules["max_bet"]:
        raise ValueError(
            f"Plinko bet must be between {fmt(rules['min_bet'])} and {fmt(rules['max_bet'])} NOVA"
        )
    # Snapshot the accepted payout table into the idempotent journal. A later
    # owner settings change must not alter an already accepted pending drop.
    payload = {
        "user_id": user_id,
        "risk": risk,
        "stake": str(stake),
        "multipliers": [str(value) for value in rules["multipliers"][risk]],
    }
    operation_id, _idem, _created = await begin_idempotent(user_id, key, "plinko_drop", payload)
    try:
        return await _process_drop(operation_id)
    except ValueError:
        raise
    except Exception:
        logging.getLogger("nova.plinko").exception("Plinko settlement is pending recovery: %s", operation_id)
        raise


async def recover_plinko_ops() -> int:
    rows = await pending_ops().find(
        {"kind": "plinko_drop", "status": "pending"}
    ).sort("updated_at", 1).limit(100).to_list(length=100)
    recovered = 0
    for row in rows:
        try:
            await _process_drop(row["_id"])
            recovered += 1
        except ValueError:
            continue
        except Exception:
            logging.getLogger("nova.plinko").exception(
                "Plinko operation recovery failed: %s", row.get("_id")
            )
    return recovered
