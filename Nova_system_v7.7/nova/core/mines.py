from __future__ import annotations

import logging
import secrets
from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from nova.core.db import mines_games, pending_ops, users
from nova.core.money import amount, fmt, mongo, subtract_amount
from nova.core.wallet import apply_wallet_delta, add_recent_transaction
from nova.core.settings import get_settings, mines_rules
from nova.core.security import require_active
from nova.core.operations import begin_idempotent, find_idempotent, complete_operation, fail_operation, due_pending_filter, defer_operation_retry
from nova.core.time import utcnow
from nova.core.logging import transaction_log
from nova.core.mines_math import calculate_dynamic_edge, calculate_multiplier, calculate_payout
from nova.core.club import credit_cashback

ACTIVE_STATUSES = ["starting", "active", "cashing_out", "cancelling"]


def _multiplier(total: int, bombs: int, safe_picks: int, house_edge_percent, dynamic_max_percent=None):
    return calculate_multiplier(total, bombs, safe_picks, house_edge_percent, max_edge_percent=dynamic_max_percent)


def _payout(stake, multiplier):
    return calculate_payout(stake, multiplier)


def _public_game(row: dict) -> dict:
    total = int(row["total_cells"])
    bombs = int(row["bomb_count"])
    revealed = [int(x) for x in (row.get("revealed_cells") or [])]
    base_edge = row.get("house_edge_percent", 6)
    max_edge = row.get("dynamic_edge_max_percent")
    effective_edge = calculate_dynamic_edge(total, bombs, len(revealed), base_edge, max_edge)
    multiplier = _multiplier(total, bombs, len(revealed), base_edge, max_edge)
    stake = amount(row["stake"])
    cashout = _payout(stake, multiplier)
    has_picks = len(revealed) > 0
    is_active = row.get("status") == "active"
    show_payout = has_picks or not is_active
    return {
        "game_id": row["_id"],
        "mode": row["mode"],
        "total_cells": total,
        "bomb_count": bombs,
        "stake": str(stake),
        "revealed_cells": revealed,
        "safe_count": len(revealed),
        "has_picks": has_picks,
        "effective_house_edge_percent": str(effective_edge),
        "multiplier": str(multiplier) if show_payout else None,
        "cashout_amount": str(cashout) if show_payout else None,
        "status": row.get("status"),
        "lost_cell": row.get("lost_cell"),
        # Hidden bomb positions are deliberately omitted during active play.
        # At settlement, reveal the entire board so players can review the round.
        "bomb_cells": sorted(int(x) for x in (row.get("bombs") or [])) if row.get("status") in {"lost", "cashed_out"} else None,
        "safe_cells": sorted(set(range(total)) - {int(x) for x in (row.get("bombs") or [])}) if row.get("status") in {"lost", "cashed_out"} else None,
        "payout": str(row.get("payout")) if row.get("payout") is not None else None,
        "can_cashout": is_active and has_picks,
        "can_cancel": is_active and not has_picks,
    }


async def _finish_cashout(game: dict) -> dict:
    game_id = game["_id"]
    user_id = int(game["user_id"])
    payout = amount(game.get("payout") or 0)
    await apply_wallet_delta(user_id, f"mines:{game_id}:cashout", payout)
    now = utcnow()
    stake = amount(game.get("stake") or 0)
    safe_count = len(game.get("revealed_cells") or [])
    multiplier = _multiplier(
        int(game["total_cells"]), int(game["bomb_count"]), safe_count,
        game.get("house_edge_percent", 6), game.get("dynamic_edge_max_percent"),
    )
    net = subtract_amount(payout, stake)
    await add_recent_transaction(user_id, {
        "id": f"mines:{game_id}:round",
        "type": "mines_round",
        "result": "win" if net > 0 else ("loss" if net < 0 else "push"),
        "amount": str(abs(net)),
        "net": str(net),
        "stake": str(stake),
        "payout": str(payout),
        "multiplier": str(multiplier),
        "mode": str(game.get("mode") or ""),
        "safe_picks": safe_count,
        "bomb_count": int(game["bomb_count"]),
        "at": now,
    }, f"recent:mines:{game_id}:round")
    loss = max(amount("0"), stake - payout)
    # Credit before finalizing the cashout status. If the process stops here,
    # the cashing_out recovery path retries this same idempotent cashback key.
    cashback = await credit_cashback(user_id, loss, f"mines:{game_id}:cashout")
    await mines_games().update_one({"_id": game_id, "status": "cashing_out"}, {
        "$set": {
            "status": "cashed_out", "finished_at": now, "updated_at": now,
            "cashback_processed": True, "cashback_credited": mongo(cashback),
        },
        "$unset": {"active_user_id": ""},
    })
    await transaction_log("Mines round · Cashout", {
        "Player": user_id, "Game": game_id, "Mode": game.get("mode", "—"),
        "Result": "CASHED OUT", "Bet": fmt(stake), "Payout": fmt(payout),
        "Net result": fmt(net), "Multiplier": f"{multiplier}×",
        "Cashback": fmt(cashback),
        "Bomb count": int(game["bomb_count"]), "Board size": int(game["total_cells"]),
        "Safe picks": safe_count,
    }, event_id=f"mines:{game_id}:settled")
    return _public_game(await mines_games().find_one({"_id": game_id}))


async def _recover_start_without_journal(row: dict) -> dict | None:
    """Reconcile an orphaned `starting` row without risking a double debit.

    The wallet debit and its operation marker are written atomically to one
    user document. If the marker exists, the player paid and the game can be
    safely resumed. Without the marker, the start never charged the player and
    the stale row can be released so a fresh round can be created.
    """
    game_id = str(row["_id"])
    user_id = int(row["user_id"])
    debit_marker = f"mines:{game_id}:stake"
    charged = await users().find_one(
        {"user_id": user_id, "nova.applied_ops": debit_marker}, {"_id": 1}
    )
    now = utcnow()
    if charged:
        await mines_games().update_one(
            {"_id": game_id, "user_id": user_id, "status": "starting"},
            {"$set": {"status": "active", "updated_at": now, "recovered_without_journal": True}},
        )
        latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
        if latest and latest.get("status") in {"active", "lost", "cashed_out", "cashing_out"}:
            log = logging.getLogger("nova.mines")
            log.warning("Recovered paid Mines start without journal: game_id=%s user_id=%s", game_id, user_id)
            if latest.get("status") == "cashing_out":
                return await _finish_cashout(latest)
            return _public_game(latest)
        return None

    await mines_games().update_one(
        {"_id": game_id, "user_id": user_id, "status": "starting"},
        {"$set": {"status": "failed", "error": "start_journal_missing", "updated_at": now},
         "$unset": {"active_user_id": ""}},
    )
    logging.getLogger("nova.mines").warning(
        "Released uncharged orphaned Mines start: game_id=%s user_id=%s", game_id, user_id
    )
    return None


async def active_mines_game(user_id: int) -> dict | None:
    row = await mines_games().find_one({"user_id": int(user_id), "status": {"$in": ACTIVE_STATUSES}})
    if not row:
        return None
    if row.get("status") == "starting":
        # Recover a game if the API process stopped between reserving the game,
        # debiting the stake, and changing its state to active. An orphaned row
        # is reconciled from the atomic wallet marker instead of raising a 500.
        op = await pending_ops().find_one({"_id": row["_id"]})
        if not op or op.get("status") == "failed":
            return await _recover_start_without_journal(row)
        try:
            return await _process_start(row["_id"])
        except (KeyError, TypeError) as exc:
            logging.getLogger("nova.mines").exception(
                "Malformed Mines start journal; attempting marker-based recovery: %s", row.get("_id")
            )
            latest = await mines_games().find_one({"_id": row["_id"], "user_id": int(user_id), "status": "starting"})
            if latest:
                return await _recover_start_without_journal(latest)
            raise ValueError("Mines round changed during recovery. Please reload the game.") from exc
    if row.get("status") == "cashing_out":
        return await _finish_cashout(row)
    if row.get("status") == "cancelling":
        return await _finish_cancel(row)
    return _public_game(row)


async def _process_start(operation_id: str) -> dict:
    op = await pending_ops().find_one({"_id": operation_id})
    if not op:
        raise ValueError("Mines operation not found")
    if op.get("status") == "failed":
        raise ValueError(op.get("error") or "Mines game could not be started")
    payload = op.get("payload") or {}
    user_id = int(payload["user_id"])
    row = await mines_games().find_one({"_id": operation_id})
    if row and row.get("status") in {"active", "lost", "cashed_out", "cashing_out"}:
        if row.get("status") == "cashing_out":
            return await _finish_cashout(row)
        await complete_operation(operation_id, result={"game_id": operation_id})
        return _public_game(row)
    if not row:
        settings = await get_settings()
        mode = payload["mode"]
        total, bombs = int(payload["total_cells"]), int(payload["bomb_count"])
        row = {
            "_id": operation_id, "user_id": user_id, "active_user_id": user_id,
            "mode": mode, "total_cells": total, "bomb_count": bombs,
            "bombs": sorted(secrets.SystemRandom().sample(range(total), bombs)),
            "stake": mongo(payload["stake"]),
            "house_edge_percent": mongo(payload.get("house_edge_percent", settings["mines_house_edge_percent"])),
            "dynamic_edge_max_percent": mongo(payload.get("dynamic_edge_max_percent", settings.get("mines_dynamic_edge_max_percent", 18.0))),
            "revealed_cells": [], "status": "starting", "version": 0,
            "created_at": utcnow(), "updated_at": utcnow(),
        }
        try:
            await mines_games().insert_one(row)
        except DuplicateKeyError as exc:
            await fail_operation(operation_id, "You already have an active Mines game")
            raise ValueError("You already have an active Mines game") from exc
    try:
        await apply_wallet_delta(user_id, f"mines:{operation_id}:stake", -amount(payload["stake"]), require_available=True)
    except ValueError as exc:
        await mines_games().update_one({"_id": operation_id, "status": "starting"}, {
            "$set": {"status": "failed", "updated_at": utcnow()}, "$unset": {"active_user_id": ""},
        })
        await fail_operation(operation_id, str(exc))
        raise
    now = utcnow()
    await mines_games().update_one({"_id": operation_id, "status": "starting"}, {
        "$set": {"status": "active", "updated_at": now},
    })
    result = _public_game(await mines_games().find_one({"_id": operation_id}))
    await complete_operation(operation_id, result={"game_id": operation_id})
    return result


def _due_game_recovery_query(status: str, now=None) -> dict:
    now = now or utcnow()
    return {"status": status, "$or": [
        {"recovery_next_at": {"$exists": False}},
        {"recovery_next_at": None},
        {"recovery_next_at": {"$lte": now}},
    ]}


async def _defer_game_recovery(game_id: str, status: str, error: Exception | str) -> tuple[int, int] | None:
    # Keep the retry metadata attached only to the same in-flight state. If a
    # concurrent player/API request finalized the game, do not write stale retry data.
    selector = {"_id": game_id, "status": status}
    row = await mines_games().find_one(selector, {"recovery_attempts": 1})
    if not row:
        return None
    attempts = int(row.get("recovery_attempts") or 0) + 1
    delay = min(30 * (2 ** min(attempts - 1, 10)), 1800)
    changed = await mines_games().update_one(selector, {"$set": {
        "recovery_attempts": attempts,
        "recovery_next_at": utcnow() + timedelta(seconds=delay),
        "recovery_last_error": str(error)[:500],
    }})
    if getattr(changed, "modified_count", 0) != 1:
        return None
    return attempts, delay


async def recover_mines_ops() -> int:
    """Recover interrupted starts and cashouts without requiring a player retry."""
    recovered = 0
    starts = await pending_ops().find(due_pending_filter("mines_start")).sort("updated_at", 1).limit(100).to_list(length=100)
    for op in starts:
        try:
            await _process_start(op["_id"])
            recovered += 1
        except ValueError as exc:
            # Insufficient balance and other known no-debit failures are marked
            # failed by _process_start. Defer only if the journal remains pending.
            retry = await defer_operation_retry(op["_id"], exc)
            if retry:
                logging.getLogger("nova.mines").warning(
                    "Mines start recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    op.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
        except Exception as exc:
            retry = await defer_operation_retry(op["_id"], exc)
            if retry:
                logging.getLogger("nova.mines").warning(
                    "Mines start recovery deferred: operation=%s attempt=%s retry_in=%ss error=%s",
                    op.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    cancellations = await mines_games().find(_due_game_recovery_query("cancelling")).sort("updated_at", 1).limit(100).to_list(length=100)
    for game in cancellations:
        try:
            await _finish_cancel(game)
            recovered += 1
        except Exception as exc:
            retry = await _defer_game_recovery(str(game["_id"]), "cancelling", exc)
            if retry:
                logging.getLogger("nova.mines").warning(
                    "Mines cancellation recovery deferred: game=%s attempt=%s retry_in=%ss error=%s",
                    game.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    cashouts = await mines_games().find(_due_game_recovery_query("cashing_out")).sort("updated_at", 1).limit(100).to_list(length=100)
    for game in cashouts:
        try:
            await _finish_cashout(game)
            recovered += 1
        except Exception as exc:
            retry = await _defer_game_recovery(str(game["_id"]), "cashing_out", exc)
            if retry:
                logging.getLogger("nova.mines").warning(
                    "Mines cashout recovery deferred: game=%s attempt=%s retry_in=%ss error=%s",
                    game.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    # Recover the narrow crash window after a bomb result was committed but
    # before Casino Cashback was credited. The cashback operation is idempotent.
    lost_query = _due_game_recovery_query("lost")
    lost_query["cashback_processed"] = {"$ne": True}
    lost_games = await mines_games().find(lost_query).sort("updated_at", 1).limit(100).to_list(length=100)
    for game in lost_games:
        try:
            cash = await credit_cashback(int(game["user_id"]), amount(game["stake"]), f"mines:{game['_id']}:loss")
            await mines_games().update_one({"_id": game["_id"], "cashback_processed": {"$ne": True}}, {"$set": {"cashback_processed": True, "cashback_credited": mongo(cash)}})
            recovered += 1
        except Exception as exc:
            retry = await _defer_game_recovery(str(game["_id"]), "lost", exc)
            if retry:
                logging.getLogger("nova.mines").warning(
                    "Mines cashback recovery deferred: game=%s attempt=%s retry_in=%ss error=%s",
                    game.get("_id"), retry[0], retry[1], str(exc)[:240],
                )
    return recovered


async def start_mines(user_id: int, mode: str, stake_value, key: str, custom_bombs: int | None = None) -> dict:
    user_id = int(user_id)
    await require_active(user_id)
    existing = await find_idempotent(user_id, key, "mines_start")
    if existing:
        return await _process_start(existing["operation_id"])

    settings = await get_settings()
    rules = mines_rules(settings)
    stake = amount(stake_value)
    minimum, maximum = rules["min_bet"], rules["max_bet"]
    if stake < minimum or stake > maximum:
        raise ValueError(f"Mines bet must be between {fmt(minimum)} and {fmt(maximum)} NOVA")
    if mode == "bomb":
        total, bombs = 9, 1
    elif mode == "classic":
        total, bombs = 16, 5
    elif mode == "custom":
        try:
            bombs = int(custom_bombs)
        except (TypeError, ValueError) as exc:
            raise ValueError("Choose a valid number of bombs for Custom Mines") from exc
        total = 25
        if not rules["custom_min_bombs"] <= bombs <= rules["custom_max_bombs"]:
            raise ValueError(
                f"Custom Mines requires {rules['custom_min_bombs']}–{rules['custom_max_bombs']} bombs"
            )
    else:
        raise ValueError("Unknown Mines mode")

    # Prevent a new idempotency key from starting a second active round.
    if await mines_games().find_one({"user_id": user_id, "status": {"$in": ACTIVE_STATUSES}}, {"_id": 1}):
        raise ValueError("Finish your current Mines game before starting another")
    payload = {
        "user_id": user_id, "mode": mode, "total_cells": total,
        "bomb_count": bombs, "stake": str(stake),
        "house_edge_percent": str(rules["house_edge_percent"]),
        "dynamic_edge_max_percent": str(rules["dynamic_edge_max_percent"]),
    }
    operation_id, _idem, _created = await begin_idempotent(user_id, key, "mines_start", payload)
    return await _process_start(operation_id)


async def _finish_cancel(game: dict) -> dict:
    game_id = str(game["_id"])
    user_id = int(game["user_id"])
    stake = amount(game.get("stake") or 0)
    now = utcnow()
    await apply_wallet_delta(user_id, f"mines:{game_id}:cancel_refund", stake)
    await mines_games().update_one({"_id": game_id, "user_id": user_id, "status": "cancelling"}, {
        "$set": {"status": "cancelled", "finished_at": now, "updated_at": now, "refund_amount": mongo(stake)},
        "$unset": {"active_user_id": ""},
    })
    await transaction_log("Mines round · Cancelled before first pick", {
        "Player": user_id, "Game": game_id, "Refund": fmt(stake), "Result": "CANCELLED",
    }, event_id=f"mines:{game_id}:cancelled")
    latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
    return _public_game(latest)


async def cancel_mines(user_id: int, game_id: str) -> dict:
    user_id = int(user_id)
    row = await mines_games().find_one({"_id": game_id, "user_id": user_id})
    if not row:
        raise ValueError("Mines game not found")
    if row.get("status") == "cancelling":
        return await _finish_cancel(row)
    if row.get("status") != "active":
        raise ValueError("This Mines game can no longer be cancelled")
    if row.get("revealed_cells"):
        raise ValueError("Mines cannot be cancelled after the first tile has been selected")
    claimed = await mines_games().update_one(
        {"_id": game_id, "user_id": user_id, "status": "active", "version": int(row.get("version") or 0), "revealed_cells": {"$size": 0}},
        {"$set": {"status": "cancelling", "updated_at": utcnow()}},
    )
    if claimed.modified_count != 1:
        latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
        if latest and latest.get("status") == "cancelling":
            return await _finish_cancel(latest)
        raise ValueError("A tile was selected or the game changed; this round cannot be cancelled")
    latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
    return await _finish_cancel(latest)


async def reveal_mines_cell(user_id: int, game_id: str, cell: int) -> dict:
    user_id, cell = int(user_id), int(cell)
    for _attempt in range(8):
        row = await mines_games().find_one({"_id": game_id, "user_id": user_id})
        if not row:
            raise ValueError("Mines game not found")
        if row.get("status") != "active":
            if row.get("status") == "cashing_out":
                return await _finish_cashout(row)
            return _public_game(row)
        total = int(row["total_cells"])
        if not 0 <= cell < total:
            raise ValueError("That tile is outside the board")
        revealed = [int(x) for x in (row.get("revealed_cells") or [])]
        if cell in revealed:
            return _public_game(row)
        version = int(row.get("version") or 0)
        now = utcnow()
        if cell in (row.get("bombs") or []):
            result = await mines_games().update_one(
                {"_id": game_id, "user_id": user_id, "status": "active", "version": version},
                {"$set": {"status": "lost", "lost_cell": cell, "finished_at": now, "updated_at": now},
                 "$inc": {"version": 1}, "$unset": {"active_user_id": ""}},
            )
            if result.modified_count == 1:
                stake = amount(row["stake"])
                await add_recent_transaction(user_id, {
                    "id": f"mines:{game_id}:round",
                    "type": "mines_round",
                    "result": "loss",
                    "amount": str(stake),
                    "net": str(-stake),
                    "stake": str(stake),
                    "payout": "0.00",
                    "multiplier": "0.0000",
                    "mode": str(row.get("mode") or ""),
                    "safe_picks": len(revealed),
                    "bomb_count": int(row["bomb_count"]),
                    "at": now,
                }, f"recent:mines:{game_id}:round")
                cashback = await credit_cashback(user_id, stake, f"mines:{game_id}:loss")
                await mines_games().update_one({"_id": game_id, "status": "lost"}, {"$set": {"cashback_processed": True, "cashback_credited": mongo(cashback)}})
                await transaction_log("Mines round · Lost", {
                    "Player": user_id, "Game": game_id, "Mode": row.get("mode", "—"),
                    "Result": "LOST", "Bet": fmt(stake), "Payout": fmt(0),
                    "Net result": fmt(-stake), "Multiplier": "0×",
                    "Bomb count": int(row["bomb_count"]), "Board size": int(row["total_cells"]),
                    "Safe picks": len(revealed), "Hit cell": cell, "Cashback": fmt(cashback),
                }, event_id=f"mines:{game_id}:settled")
                return _public_game(await mines_games().find_one({"_id": game_id}))
        else:
            result = await mines_games().update_one(
                {"_id": game_id, "user_id": user_id, "status": "active", "version": version,
                 "revealed_cells": {"$ne": cell}},
                {"$addToSet": {"revealed_cells": cell}, "$inc": {"version": 1}, "$set": {"updated_at": now}},
            )
            if result.modified_count == 1:
                return _public_game(await mines_games().find_one({"_id": game_id}))
    latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
    if not latest:
        raise ValueError("Mines game not found")
    return _public_game(latest)


async def cashout_mines(user_id: int, game_id: str) -> dict:
    user_id = int(user_id)
    row = await mines_games().find_one({"_id": game_id, "user_id": user_id})
    if not row:
        raise ValueError("Mines game not found")
    if row.get("status") == "cashed_out":
        return _public_game(row)
    if row.get("status") == "cashing_out":
        return await _finish_cashout(row)
    if row.get("status") != "active":
        raise ValueError("This Mines game is no longer active")
    safe_count = len(row.get("revealed_cells") or [])
    if safe_count < 1:
        raise ValueError("Reveal at least one safe tile before cashing out")
    multiplier = _multiplier(
        int(row["total_cells"]), int(row["bomb_count"]), safe_count,
        row.get("house_edge_percent", 6), row.get("dynamic_edge_max_percent"),
    )
    payout = _payout(amount(row["stake"]), multiplier)
    now = utcnow()
    claimed = await mines_games().update_one(
        {"_id": game_id, "user_id": user_id, "status": "active", "version": int(row.get("version") or 0)},
        {"$set": {"status": "cashing_out", "payout": mongo(payout), "updated_at": now}, "$inc": {"version": 1}},
    )
    if claimed.modified_count != 1:
        latest = await mines_games().find_one({"_id": game_id, "user_id": user_id})
        if latest and latest.get("status") == "cashing_out":
            return await _finish_cashout(latest)
        if latest and latest.get("status") == "cashed_out":
            return _public_game(latest)
        raise ValueError("The game changed. Please try cashing out again")
    row = await mines_games().find_one({"_id": game_id})
    return await _finish_cashout(row)

