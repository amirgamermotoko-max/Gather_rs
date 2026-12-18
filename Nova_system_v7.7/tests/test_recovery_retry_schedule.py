from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from nova.core import market, operations, time as nova_time


class FakePendingOps:
    def __init__(self, row):
        self.row = dict(row)

    async def find_one(self, query, projection=None):
        if self.row.get("_id") != query.get("_id"):
            return None
        if self.row.get("status") != query.get("status"):
            return None
        return {key: self.row[key] for key in (projection or self.row) if key in self.row}

    async def update_one(self, query, update):
        if self.row.get("_id") != query.get("_id") or self.row.get("status") != query.get("status"):
            return SimpleNamespace(modified_count=0)
        self.row.update(update.get("$set") or {})
        return SimpleNamespace(modified_count=1)


def test_due_pending_filter_keeps_legacy_rows_eligible_and_scopes_kind():
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    query = operations.due_pending_filter("marketplace_buy", now)

    assert query["status"] == "pending"
    assert query["kind"] == "marketplace_buy"
    assert query["$or"] == [
        {"next_retry_at": {"$exists": False}},
        {"next_retry_at": None},
        {"next_retry_at": {"$lte": now}},
    ]


@pytest.mark.asyncio
async def test_retry_backoff_increases_and_never_changes_operation_status(monkeypatch):
    fixed_now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(nova_time, "utcnow", lambda: fixed_now)
    collection = FakePendingOps({"_id": "op-1", "status": "pending", "retry_attempts": 0})
    monkeypatch.setattr(operations, "pending_ops", lambda: collection)

    assert await operations.defer_operation_retry("op-1", "temporary") == (1, 30)
    assert await operations.defer_operation_retry("op-1", "temporary") == (2, 60)
    assert await operations.defer_operation_retry("op-1", "temporary") == (3, 120)
    assert collection.row["status"] == "pending"
    assert collection.row["next_retry_at"] == fixed_now + timedelta(seconds=120)
    assert collection.row["last_recovery_error"] == "temporary"


@pytest.mark.asyncio
async def test_retry_scheduler_ignores_terminal_operation(monkeypatch):
    collection = FakePendingOps({"_id": "op-2", "status": "failed", "retry_attempts": 4})
    monkeypatch.setattr(operations, "pending_ops", lambda: collection)

    assert await operations.defer_operation_retry("op-2", "should not retry") is None
    assert collection.row["retry_attempts"] == 4
    assert "next_retry_at" not in collection.row


def test_marketplace_listing_recovery_query_respects_backoff_time():
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    query = market._due_marketplace_listing_query("cancelling", now)

    assert query["status"] == "cancelling"
    assert query["$or"] == [
        {"recovery_next_at": {"$exists": False}},
        {"recovery_next_at": None},
        {"recovery_next_at": {"$lte": now}},
    ]


@pytest.mark.asyncio
async def test_marketplace_listing_recovery_defers_only_the_same_inflight_status(monkeypatch):
    fixed_now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(nova_time, "utcnow", lambda: fixed_now)
    monkeypatch.setattr(market, "utcnow", lambda: fixed_now)
    collection = FakePendingOps({"_id": "listing-1", "status": "cancelling", "recovery_attempts": 0})
    monkeypatch.setattr(market, "marketplace", lambda: collection)

    assert await market._defer_marketplace_listing_recovery("listing-1", "cancelling", "temporary") == (1, 30)
    assert collection.row["recovery_next_at"] == fixed_now + timedelta(seconds=30)

    # A row which already left the in-flight status is never rescheduled.
    collection.row["status"] = "cancelled"
    assert await market._defer_marketplace_listing_recovery("listing-1", "cancelling", "stale") is None
    assert collection.row["recovery_attempts"] == 1
