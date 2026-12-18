"""Server-authoritative three-reel Slot game using scores 1 through 64."""
from __future__ import annotations
import secrets
from decimal import Decimal
from nova.core.db import pending_ops, slot_games
from nova.core.money import amount, fmt, mongo
from nova.core.settings import get_settings
from nova.core.security import require_active
from nova.core.operations import begin_idempotent, find_idempotent, complete_operation, fail_operation, due_pending_filter, defer_operation_retry
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.club import credit_cashback
from nova.core.logging import transaction_log
from nova.core.time import utcnow

# Value = (x * 1) + (y * 4) + (z * 16) + 1 where:
# BAR = 0, 🍇 = 1, 🍋 = 2, 7️⃣ = 3 -> score 1 = BAR/BAR/BAR, score 64 = 7️⃣/7️⃣/7️⃣.
SYMBOLS = ["BAR", "🍇", "🍋", "7️⃣"]
JACKPOT_SYMBOL = "7️⃣"


def _outcome_from_score(score: int) -> list[str]:
    value = int(score)
    if not 1 <= value <= 64:
        raise ValueError("Slot score must be between 1 and 64")
    idx = value - 1
    x = idx % 4
    y = (idx // 4) % 4
    z = (idx // 16) % 4
    return [SYMBOLS[x], SYMBOLS[y], SYMBOLS[z]]


def _multiplier(score: int, ranges: list[dict]) -> Decimal:
    for item in ranges:
        if int(item["min_score"]) <= score <= int(item["max_score"]):
            return Decimal(str(item["multiplier"]))
    raise ValueError("Slot score table does not cover the generated score")


async def slot_rules() -> dict:
    cfg = await get_settings()
    jackpot = next((item for item in (cfg.get("slot_score_ranges") or []) if int(item.get("min_score", -1)) <= 64 <= int(item.get("max_score", -1))), {"multiplier": 10})
    return {"enabled": bool(cfg.get("slot_enabled")), "min_bet": str(amount(cfg.get("slot_min_bet", 1))), "max_bet": str(amount(cfg.get("slot_max_bet", 10000))), "score_count": 64, "jackpot_multiplier": str(jackpot.get("multiplier", 10))}


async def _process(operation_id: str) -> dict:
    op = await pending_ops().find_one({"_id": operation_id})
    if not op:
        raise ValueError("Slot operation not found")
    if op.get("status") == "complete":
        return op.get("result") or {"status": "complete"}
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Slot round failed")
    payload = op.get("payload") or {}
    uid = int(payload["user_id"])
    stake = amount(payload["stake"])
    score = int(payload["score"])
    payout = amount(Decimal(str(stake)) * Decimal(str(payload["multiplier"])))
    try:
        await apply_wallet_delta(uid, f"slot:{operation_id}:stake", -stake, require_available=True)
    except ValueError as exc:
        # apply_wallet_delta raises only when the stable debit marker was not
        # applied. It is therefore safe to close this no-debit operation.
        await fail_operation(operation_id, str(exc))
        raise
    await pending_ops().update_one({"_id": operation_id}, {"$set": {"step": "stake_paid", "updated_at": utcnow()}})
    if payout > 0:
        await apply_wallet_delta(uid, f"slot:{operation_id}:payout", payout)
    loss = max(Decimal("0.00"), stake - payout)
    cashback = await credit_cashback(uid, loss, operation_id)
    now = utcnow()
    symbols = _outcome_from_score(score)
    net = payout - stake
    await add_recent_transaction(uid, {
        "id": f"slot:{operation_id}:round",
        "type": "slot_round",
        "result": "win" if net > 0 else ("loss" if net < 0 else "push"),
        "amount": str(abs(net)),
        "net": str(net),
        "stake": str(stake),
        "payout": str(payout),
        "multiplier": str(payload["multiplier"]),
        "score": score,
        "symbols": symbols,
        "at": now,
    }, f"recent:slot:{operation_id}:round")
    result = {
        "game_id": operation_id, "status": "complete", "stake": str(stake), "payout": str(payout),
        "net": str(net), "score": score, "symbols": symbols, "multiplier": str(payload["multiplier"]),
        "jackpot": score == 64,
        "cashback_credited": str(cashback),
    }
    await slot_games().update_one({"_id": operation_id}, {"$setOnInsert": {"user_id": uid, "score": score, "symbols": symbols, "stake": mongo(stake), "payout": mongo(payout), "created_at": now}}, upsert=True)
    await complete_operation(operation_id, result=result)
    await transaction_log("Slot round", {"Player": uid, "Game": operation_id, "Score": f"{score}/64", "Stake": fmt(stake), "Payout": fmt(payout), "Net": fmt(net), "Cashback": fmt(cashback), "Result": "WIN" if payout > stake else "LOST" if payout < stake else "PUSH"}, event_id=operation_id)
    return result


async def play_slot(user_id: int, stake_value, key: str) -> dict:
    uid = int(user_id)
    await require_active(uid)
    existing = await find_idempotent(uid, key, "slot_play")
    if existing:
        return await _process(existing["operation_id"])
    cfg = await get_settings()
    if not cfg.get("slot_enabled"):
        raise ValueError("Slot is currently unavailable")
    stake = amount(stake_value)
    min_bet, max_bet = amount(cfg["slot_min_bet"]), amount(cfg["slot_max_bet"])
    if stake < min_bet or stake > max_bet:
        raise ValueError(f"Slot bet must be between {fmt(min_bet)} and {fmt(max_bet)} NOVA")
    score = secrets.randbelow(64) + 1
    multiplier = _multiplier(score, cfg.get("slot_score_ranges") or [])
    payload = {"user_id": uid, "stake": str(stake), "score": score, "multiplier": str(multiplier)}
    operation_id, _, _ = await begin_idempotent(uid, key, "slot_play", payload)
    try:
        return await _process(operation_id)
    except Exception:
        # A pending journal is intentionally retained if any wallet effect was applied;
        # the periodic recovery loop can safely replay the operation markers.
        raise


async def recover_slot_ops() -> int:
    rows = await pending_ops().find(due_pending_filter("slot_play")).sort("updated_at", 1).limit(100).to_list(length=100)
    recovered = 0
    for row in rows:
        try:
            await _process(row["_id"])
            recovered += 1
        except Exception as exc:
            import logging
            retry = await defer_operation_retry(row["_id"], exc)
            if retry:
                logging.getLogger("nova.slot").warning(
                    "Slot recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    row.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    return recovered
