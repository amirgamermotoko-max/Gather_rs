import asyncio

import config
from bson.decimal128 import Decimal128
from nova.api.routes import owner as owner_routes
import nova.core.db as db_module


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    async def to_list(self, length=1):
        return self.rows[:length]


class FakeCollection:
    def __init__(self, rows=None, count=0):
        self.rows = rows or []
        self.count = count
        self.pipeline = None

    async def aggregate(self, pipeline):
        self.pipeline = pipeline
        return FakeCursor(self.rows)

    async def count_documents(self, query):
        return self.count


def test_owner_overview_rounds_derived_wallet_statistics(monkeypatch):
    owner_id = 7654321
    monkeypatch.setattr(config, "OWNER_ID", owner_id)
    users = FakeCollection([{
        "wallets": 2,
        "available": Decimal128("1.234567"),
        "locked": Decimal128("2.345678"),
        "mean_balance": Decimal128("1.23456789"),
    }])
    marketplace = FakeCollection(count=4)
    auctions = FakeCollection(count=2)
    airdrops = FakeCollection(count=3)
    admin_logs = FakeCollection(count=1)
    admin_access = FakeCollection(count=5)

    monkeypatch.setattr(owner_routes, "users", lambda: users)
    monkeypatch.setattr(owner_routes, "marketplace", lambda: marketplace)
    monkeypatch.setattr(owner_routes, "auctions", lambda: auctions)
    monkeypatch.setattr(owner_routes, "airdrops", lambda: airdrops)
    monkeypatch.setattr(owner_routes, "admin_logs", lambda: admin_logs)
    monkeypatch.setattr(db_module, "admin_access", lambda: admin_access)
    async def treasury_snapshot():
        return {"address": "nova_test", "balance": "8.00"}
    monkeypatch.setattr(owner_routes, "treasury_snapshot", treasury_snapshot)

    result = asyncio.run(owner_routes.overview(tg={"id": owner_id}))

    assert result["available_supply"] == "1.23"
    assert result["locked_supply"] == "2.35"
    assert result["circulating_supply"] == "3.58"
    assert result["average_wallet"] == "1.23"
    assert result["counts"] == {
        "active_marketplace": 4, "active_auctions": 2, "airdrop_codes": 3, "admins": 5,
        "pending_purchase_requests": 4, "players": 0,
    }
