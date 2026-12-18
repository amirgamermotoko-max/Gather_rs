from __future__ import annotations
from datetime import timedelta
from uuid import uuid4
from pymongo.errors import DuplicateKeyError
from nova.core.db import pending_ops, idempotency
from nova.core.time import utcnow

async def find_idempotent(user_id: int, key: str, kind: str) -> dict | None:
    """Return an existing request and repair its journal row before replay.

    Call this before checking mutable business state so a repeat confirmation
    after a successful operation can return its original result.
    """
    key = (key or "").strip()
    if not 8 <= len(key) <= 128:
        raise ValueError("Invalid idempotency key")
    existing = await idempotency().find_one({"user_id": int(user_id), "key": key})
    if not existing:
        return None
    if existing.get("kind") != kind:
        raise ValueError("This idempotency key has already been used for a different request")
    operation_id = existing["operation_id"]
    await pending_ops().update_one({"_id": operation_id}, {"$setOnInsert": {
        "kind": kind, "payload": existing.get("payload") or {},
        "status": existing.get("status", "pending"),
        "created_at": existing.get("created_at", utcnow()), "updated_at": utcnow(),
    }}, upsert=True)
    return existing

async def begin_idempotent(user_id: int, key: str, kind: str, payload: dict) -> tuple[str, dict, bool]:
    key = (key or "").strip()
    if not 8 <= len(key) <= 128:
        raise ValueError("Invalid idempotency key")
    existing = await idempotency().find_one({"user_id": int(user_id), "key": key})
    if existing:
        if existing.get("kind") != kind or existing.get("payload") != payload:
            raise ValueError("This idempotency key has already been used for a different request")
        operation_id = existing["operation_id"]
        # Repair the tiny crash window between writing the idempotency row and journal row.
        await pending_ops().update_one({"_id": operation_id}, {"$setOnInsert": {
            "kind": kind, "payload": payload, "status": existing.get("status", "pending"),
            "created_at": existing.get("created_at", utcnow()), "updated_at": utcnow(),
        }}, upsert=True)
        return operation_id, existing, False

    operation_id = f"{int(user_id)}:{uuid4().hex}"
    now = utcnow()
    row = {"user_id": int(user_id), "key": key, "operation_id": operation_id, "kind": kind,
           "payload": payload, "status": "pending", "created_at": now}
    try:
        await idempotency().insert_one(row)
    except DuplicateKeyError:
        existing = await idempotency().find_one({"user_id": int(user_id), "key": key})
        if not existing or existing.get("kind") != kind or existing.get("payload") != payload:
            raise ValueError("This idempotency key has already been used for a different request")
        operation_id = existing["operation_id"]
        await pending_ops().update_one({"_id": operation_id}, {"$setOnInsert": {
            "kind": kind, "payload": payload, "status": existing.get("status", "pending"),
            "created_at": existing.get("created_at", utcnow()), "updated_at": utcnow(),
        }}, upsert=True)
        return operation_id, existing, False
    await pending_ops().update_one({"_id": operation_id}, {"$setOnInsert": {
        "kind": kind, "payload": payload, "status": "pending", "created_at": now, "updated_at": now,
    }}, upsert=True)
    return operation_id, row, True

async def update_operation(operation_id: str, **changes) -> None:
    changes["updated_at"] = utcnow()
    await pending_ops().update_one({"_id": operation_id}, {"$set": changes})
    idem_changes = {"status": changes.get("status", "pending")}
    if changes.get("status") in {"complete", "failed"}:
        idem_changes["expires_at"] = utcnow() + timedelta(days=7)
    await idempotency().update_one({"operation_id": operation_id}, {"$set": idem_changes})

async def operation_result(operation_id: str) -> dict | None:
    return await pending_ops().find_one({"_id": operation_id}, {"_id": 0})

async def complete_operation(operation_id: str, *, result: dict | None = None) -> None:
    await update_operation(operation_id, status="complete", result=result or {}, completed_at=utcnow(),
                           expires_at=utcnow() + timedelta(days=7))

async def fail_operation(operation_id: str, reason: str) -> None:
    await update_operation(operation_id, status="failed", error=str(reason)[:500], completed_at=utcnow(),
                           expires_at=utcnow() + timedelta(days=7))


def due_pending_filter(kind: str | None = None, now=None) -> dict:
    """Select pending journal rows whose retry backoff has elapsed.

    Rows created before retry scheduling have no next_retry_at and remain
    immediately eligible, preserving compatibility with existing journals.
    """
    from nova.core.time import utcnow
    now = now or utcnow()
    query = {"status": "pending", "$or": [
        {"next_retry_at": {"$exists": False}},
        {"next_retry_at": None},
        {"next_retry_at": {"$lte": now}},
    ]}
    if kind is not None:
        query["kind"] = kind
    return query


async def defer_operation_retry(operation_id: str, error: Exception | str, *, base_seconds: int = 30, max_seconds: int = 1800) -> tuple[int, int] | None:
    """Back off a still-pending operation without changing its financial state.

    This is only scheduling metadata. It never completes, fails, debits, or
    credits an operation, so recovery remains idempotent and safe to replay.
    """
    from nova.core.time import utcnow
    now = utcnow()
    row = await pending_ops().find_one({"_id": operation_id, "status": "pending"}, {"retry_attempts": 1})
    if not row:
        return None
    attempts = int(row.get("retry_attempts") or 0) + 1
    delay = min(max(1, int(base_seconds)) * (2 ** min(attempts - 1, 10)), max(1, int(max_seconds)))
    await pending_ops().update_one({"_id": operation_id, "status": "pending"}, {"$set": {
        "retry_attempts": attempts,
        "next_retry_at": now + timedelta(seconds=delay),
        "last_recovery_error": str(error)[:500],
        "updated_at": now,
    }})
    return attempts, delay
