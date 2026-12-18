from __future__ import annotations
import asyncio
import logging
import re
import time
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from nova.core.db import users, marketplace, auctions
from nova.core.leaderboard import get_leaderboard
from nova.core.money import rounded_amount
from nova.core.nova_price import get_nova_price_series
from nova.core.security import current_user
from nova.core.wallet import treasury_snapshot

log = logging.getLogger("nova.explore")
router = APIRouter(prefix="/api/explore", tags=["explore"])

_BINANCE_HOSTS = (
    "https://api.binance.com",
    "https://data-api.binance.vision",
)
_CACHE_TTL = 60.0
_OVERVIEW_CACHE: dict[str, tuple[float, dict]] = {}
_KLINES_CACHE: dict[tuple[str, str], tuple[float, dict]] = {}

_SPOTLIGHT_META = {
    "BTCUSDT": {"symbol": "BTC", "name": "Bitcoin"},
    "ETHUSDT": {"symbol": "ETH", "name": "Ethereum"},
    "SOLUSDT": {"symbol": "SOL", "name": "Solana"},
    "TONUSDT": {"symbol": "TON", "name": "Toncoin (Telegram)"},
}
_EXCLUDED_SUFFIXES = ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT", "BUSDUSDT", "USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "DAIUSDT")
_INTERVAL_MAP = {
    "1h": ("1m", 60),
    "4h": ("5m", 48),
    "12h": ("15m", 48),
    "1d": ("30m", 48),
}


async def _binance_get(path: str, params: dict | None = None) -> dict | list:
    last_exc: Exception | None = None
    async with httpx.AsyncClient(timeout=8.5) as client:
        for base in _BINANCE_HOSTS:
            try:
                resp = await client.get(f"{base}{path}", params=params)
                if resp.status_code == 200:
                    return resp.json()
                last_exc = RuntimeError(f"Binance HTTP {resp.status_code}")
            except Exception as exc:
                last_exc = exc
    raise HTTPException(status_code=503, detail=f"Binance market feed temporarily unavailable: {last_exc}")


async def _fetch_sparkline(pair: str) -> list[float]:
    cached = _KLINES_CACHE.get((pair, "1h"))
    now = time.time()
    if cached and cached[0] > now:
        return [pt["price"] for pt in cached[1].get("points", [])]
    try:
        raw = await _binance_get("/api/v3/klines", {"symbol": pair, "interval": "5m", "limit": 24})
        return [float(row[4]) for row in raw if len(row) >= 5]
    except Exception:
        return []


@router.get("/planet-stats")
async def explore_planet_stats(tg=Depends(current_user)):
    wealth, transfers, cards, treas = await asyncio.gather(
        get_leaderboard("wealth"),
        get_leaderboard("transfers"),
        get_leaderboard("cards"),
        treasury_snapshot(),
    )
    pipeline = [
        {"$match": {"nova.wallet_address": {"$exists": True}}},
        {"$group": {
            "_id": None,
            "wallets": {"$sum": 1},
            "available": {"$sum": {"$ifNull": ["$nova.balance", 0]}},
            "locked": {"$sum": {"$ifNull": ["$nova.locked_balance", 0]}},
        }},
    ]
    rows = await (await users().aggregate(pipeline)).to_list(length=1)
    row = rows[0] if rows else {}
    available = rounded_amount(row.get("available"))
    locked = rounded_amount(row.get("locked"))
    active_market = await marketplace().count_documents({"status": "active"})
    active_auctions = await auctions().count_documents({"status": "active"})

    return {
        "economy": {
            "wallets": int(row.get("wallets", 0)),
            "available_supply": str(available),
            "locked_supply": str(locked),
            "circulating_supply": str(available + locked),
            "treasury_balance": str(treas.get("balance", "0.00")),
            "active_marketplace": int(active_market),
            "active_auctions": int(active_auctions),
        },
        "leaderboards": {
            "wealth": (wealth.get("items") or [])[:10],
            "transfers": (transfers.get("items") or [])[:10],
            "cards": (cards.get("items") or [])[:10],
        },
    }


@router.get("/nova-price")
async def explore_nova_price(range: str = Query(default="1h"), tg=Depends(current_user)):
    return await get_nova_price_series(range)


@router.get("/market/overview")
async def explore_market_overview(tg=Depends(current_user)):
    now = time.time()
    cached = _OVERVIEW_CACHE.get("main")
    if cached and cached[0] > now:
        return {**cached[1], "cached": True}

    tickers = await _binance_get("/api/v3/ticker/24hr")
    usdt_rows = []
    spotlight_map: dict[str, dict] = {}

    for row in tickers:
        pair = str(row.get("symbol") or "")
        if not pair.endswith("USDT") or any(pair.endswith(suf) for suf in _EXCLUDED_SUFFIXES):
            continue
        last_price = float(row.get("lastPrice") or 0)
        if last_price <= 0:
            continue
        quote_vol = float(row.get("quoteVolume") or 0)
        base = pair[:-4]
        item = {
            "pair": pair,
            "symbol": base,
            "name": (_SPOTLIGHT_META.get(pair) or {}).get("name") or base,
            "price": last_price,
            "change_percent": round(float(row.get("priceChangePercent") or 0), 2),
            "high_24h": float(row.get("highPrice") or last_price),
            "low_24h": float(row.get("lowPrice") or last_price),
            "volume_usd": round(quote_vol, 2),
        }
        if pair in _SPOTLIGHT_META:
            spotlight_map[pair] = item
        usdt_rows.append(item)

    usdt_rows.sort(key=lambda r: r["volume_usd"], reverse=True)

    sparks = await asyncio.gather(
        _fetch_sparkline("BTCUSDT"),
        _fetch_sparkline("ETHUSDT"),
        _fetch_sparkline("SOLUSDT"),
        _fetch_sparkline("TONUSDT"),
    )
    for pair, spark in zip(("BTCUSDT", "ETHUSDT", "SOLUSDT", "TONUSDT"), sparks):
        if pair in spotlight_map:
            spotlight_map[pair]["sparkline"] = spark

    # Keep spotlight coins in clean order + top 150 active USD pairs below
    coins = usdt_rows[:150]
    for sp_pair in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "TONUSDT"):
        if sp_pair in spotlight_map and not any(c["pair"] == sp_pair for c in coins):
            coins.insert(0, spotlight_map[sp_pair])

    payload = {
        "currency": "USD",
        "updated_at": int(now * 1000),
        "cached": False,
        "spotlight": {
            "BTC": spotlight_map.get("BTCUSDT"),
            "ETH": spotlight_map.get("ETHUSDT"),
            "SOL": spotlight_map.get("SOLUSDT"),
            "TON": spotlight_map.get("TONUSDT"),
        },
        "coins": coins,
    }
    _OVERVIEW_CACHE["main"] = (now + _CACHE_TTL, payload)
    return payload


@router.get("/market/klines")
async def explore_market_klines(
    symbol: str = Query(..., min_length=3, max_length=20),
    interval: str = Query(default="1h"),
    tg=Depends(current_user),
):
    pair = symbol.strip().upper()
    if not pair.endswith("USDT"):
        pair = f"{pair}USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,16}USDT", pair):
        raise HTTPException(status_code=400, detail="Invalid market symbol")

    rng = interval.lower() if interval.lower() in _INTERVAL_MAP else "1h"
    now = time.time()
    cache_key = (pair, rng)
    cached = _KLINES_CACHE.get(cache_key)
    if cached and cached[0] > now:
        return {**cached[1], "cached": True}

    binance_iv, limit = _INTERVAL_MAP[rng]
    raw = await _binance_get("/api/v3/klines", {"symbol": pair, "interval": binance_iv, "limit": limit})
    points = []
    for row in raw:
        if len(row) < 6:
            continue
        points.append({
            "ts": int(row[0]),
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "price": float(row[4]),
            "volume": float(row[5]),
        })
    if not points:
        raise HTTPException(status_code=404, detail=f"No chart candles available for {pair}")

    first_p = points[0]["open"] or points[0]["price"]
    last_p = points[-1]["price"]
    pct = round(((last_p - first_p) / first_p) * 100, 2) if first_p > 0 else 0.0
    payload = {
        "pair": pair,
        "symbol": pair[:-4],
        "range": rng,
        "updated_at": int(now * 1000),
        "cached": False,
        "current_price": last_p,
        "change_percent": pct,
        "high": max(p["high"] for p in points),
        "low": min(p["low"] for p in points),
        "points": points,
    }
    _KLINES_CACHE[cache_key] = (now + _CACHE_TTL, payload)
    return payload
