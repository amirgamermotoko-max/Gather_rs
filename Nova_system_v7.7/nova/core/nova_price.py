from __future__ import annotations
import math
import secrets
import time
from nova.core.db import settings as settings_col
from nova.core.settings import get_settings

_RNG = secrets.SystemRandom()
_MAX_POINTS = 1440  # 24 hours at 1-minute resolution


def _price_collection():
    col = settings_col()
    return col.database["nova_price_history"]


def _step_price(prev: float, vel: float, low: float, high: float) -> tuple[float, float]:
    low = max(0.0001, float(low))
    high = max(low, float(high))
    span = max(0.0001, high - low)
    if high - low < 0.0001:
        return round(low, 4), 0.0

    mid = (low + high) * 0.5
    # Gentle mean-reversion + bounded stochastic impulse for realistic exchange curves
    reversion = (mid - prev) * 0.045
    shock = (_RNG.random() - 0.5) * span * 0.14
    new_vel = max(-span * 0.08, min(span * 0.08, vel * 0.62 + reversion + shock))
    nxt = prev + new_vel

    if nxt < low:
        nxt = low + min(span * 0.15, (low - nxt) * 0.55)
        new_vel = abs(new_vel) * 0.45
    elif nxt > high:
        nxt = high - min(span * 0.15, (nxt - high) * 0.55)
        new_vel = -abs(new_vel) * 0.45

    nxt = round(max(low, min(high, nxt)), 4)
    return nxt, new_vel


async def ensure_nova_price_ticks(now_sec: int | None = None) -> dict:
    cfg = await get_settings()
    low = max(0.0001, round(float(cfg.get("nova_price_min_usd", 0.0100)), 4))
    high = max(low, round(float(cfg.get("nova_price_max_usd", 0.1500)), 4))
    cur_min = (int(now_sec if now_sec is not None else time.time()) // 60) * 60

    col = _price_collection()
    doc = await col.find_one({"_id": "nova_usd_24h"})

    if not doc or not isinstance(doc.get("points"), list) or not doc["points"]:
        start_min = cur_min - (_MAX_POINTS - 1) * 60
        price = round(low + (high - low) * (0.35 + _RNG.random() * 0.30), 4)
        vel = 0.0
        pts = []
        for idx in range(_MAX_POINTS):
            ts = start_min + idx * 60
            # Subtle circadian organic wave blended with stochastic step
            wave = math.sin(idx * 0.045) * (high - low) * 0.018
            price, vel = _step_price(price + wave * 0.15, vel, low, high)
            pts.append({"ts": ts, "p": price})
        doc = {
            "_id": "nova_usd_24h",
            "min_usd": low,
            "max_usd": high,
            "velocity": vel,
            "points": pts,
        }
        await col.update_one({"_id": "nova_usd_24h"}, {"$set": doc}, upsert=True)
        return doc

    pts = list(doc["points"])
    last_ts = int(pts[-1]["ts"])
    last_price = float(pts[-1]["p"])
    vel = float(doc.get("velocity") or 0.0)
    bounds_changed = (
        abs(float(doc.get("min_usd", low)) - low) > 1e-6
        or abs(float(doc.get("max_usd", high)) - high) > 1e-6
    )

    if last_ts < cur_min:
        # Advance minute by minute up to cur_min (cap backfill to 24h)
        start_step = max(last_ts + 60, cur_min - (_MAX_POINTS - 1) * 60)
        ts = start_step
        while ts <= cur_min:
            last_price, vel = _step_price(last_price, vel, low, high)
            pts.append({"ts": ts, "p": last_price})
            ts += 60
        pts = pts[-_MAX_POINTS:]
        await col.update_one(
            {"_id": "nova_usd_24h"},
            {"$set": {"points": pts, "velocity": vel, "min_usd": low, "max_usd": high}},
            upsert=True,
        )
        doc["points"] = pts
        doc["velocity"] = vel
        doc["min_usd"] = low
        doc["max_usd"] = high
    elif bounds_changed:
        # Clamp latest tick gently if owner tightened bounds mid-minute
        clamped = round(max(low, min(high, last_price)), 4)
        pts[-1] = {"ts": last_ts, "p": clamped}
        await col.update_one(
            {"_id": "nova_usd_24h"},
            {"$set": {"points": pts, "min_usd": low, "max_usd": high}},
            upsert=True,
        )
        doc["points"] = pts
        doc["min_usd"] = low
        doc["max_usd"] = high

    return doc


def _downsample(points: list[dict], target_count: int = 120) -> list[dict]:
    if len(points) <= target_count:
        return points
    step = (len(points) - 1) / (target_count - 1)
    sampled = [points[round(i * step)] for i in range(target_count - 1)]
    sampled.append(points[-1])
    return sampled


async def get_nova_price_series(range_key: str = "1h") -> dict:
    doc = await ensure_nova_price_ticks()
    all_pts = doc.get("points") or []
    key = (range_key or "1h").lower()
    windows = {"1h": 60, "4h": 240, "12h": 720, "1d": 1440}
    if key not in windows:
        key = "1h"

    count = windows[key]
    slice_pts = all_pts[-count:]
    if key != "1h":
        slice_pts = _downsample(slice_pts, 120)

    formatted = [{"ts": int(pt["ts"]) * 1000, "price": round(float(pt["p"]), 4)} for pt in slice_pts]
    all_prices = [float(pt["p"]) for pt in all_pts] or [0.0]
    win_prices = [pt["price"] for pt in formatted] or all_prices
    cur = round(float(all_pts[-1]["p"]), 4) if all_pts else 0.0
    start_val = win_prices[0] if win_prices else cur
    change_pct = round(((cur - start_val) / start_val) * 100, 2) if start_val > 0 else 0.0

    return {
        "symbol": "NOVA",
        "quote": "USD",
        "range": key,
        "current_price": cur,
        "change_percent": change_pct,
        "high": round(max(win_prices), 4),
        "low": round(min(win_prices), 4),
        "high_24h": round(max(all_prices), 4),
        "low_24h": round(min(all_prices), 4),
        "min_usd": round(float(doc.get("min_usd", 0.01)), 4),
        "max_usd": round(float(doc.get("max_usd", 0.15)), 4),
        "updated_at": int(all_pts[-1]["ts"]) * 1000 if all_pts else int(time.time() * 1000),
        "points": formatted,
    }
