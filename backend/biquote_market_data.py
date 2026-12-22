"""Read-only, on-demand BiQuote chart fallback.

This module is deliberately isolated from the XM signal and execution pipelines.
BiQuote data is for chart display only and is never written into XM candle storage.
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timezone
from typing import Any

import requests

BASE_URL = "https://biquote.io"
TIMEOUT = (3, 8)
QUOTE_MAX_AGE_SECONDS = 300
CACHE: dict[tuple[str, str], tuple[float, Any]] = {}
CACHE_LOCK = threading.Lock()

# These are display-symbol aliases, not claims of XM contract equivalence.
PROVIDER_SYMBOLS = {
    "GOLD": "XAUUSD",
    "SILVER": "XAGUSD",
    "BTCUSD": "BTCUSD",
    "ETHUSD": "ETHUSD",
    "GER40Cash": "DE30",
    "US100Cash": "USTEC",
    "US30Cash": "US30",
}

PROVIDER_INTERVALS = {
    "M1": ("1m", None),
    "M3": ("1m", 3),
    "M5": ("5m", None),
    "M15": ("15m", None),
    "M30": ("30m", None),
    "H1": ("1h", None),
    "H2": ("1h", 2),
    "H4": ("4h", None),
    "H8": ("4h", 2),
    "D1": ("1d", None),
}
INTERVAL_SECONDS = {
    "1m": 60, "5m": 300, "15m": 900, "30m": 1800,
    "1h": 3600, "4h": 14400, "1d": 86400,
}
LIMITS = {
    "1m": 300, "5m": 288, "15m": 192, "30m": 192,
    "1h": 168, "4h": 180, "1d": 200,
}


def _cached_get_json(path: str, params: dict | None, ttl: float) -> dict:
    key = (path, repr(sorted((params or {}).items())))
    now = time.monotonic()
    with CACHE_LOCK:
        cached = CACHE.get(key)
        if cached and now - cached[0] <= ttl:
            return cached[1]

    response = requests.get(
        f"{BASE_URL}{path}",
        params=params,
        headers={"Accept": "application/json", "User-Agent": "XM-Trade-Bot-read-only-chart/1.0"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("BiQuote returned an unexpected JSON shape")

    with CACHE_LOCK:
        CACHE[key] = (time.monotonic(), payload)
    return payload


def _parse_time(value: Any) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("BiQuote candle timestamp is missing")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("BiQuote timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)


def _valid_bar(raw: dict) -> dict | None:
    try:
        stamp = _parse_time(raw.get("openTime"))
        values = [float(raw[key]) for key in ("open", "high", "low", "close")]
        if not all(math.isfinite(value) and value > 0 for value in values):
            return None
        opened, high, low, closed = values
        if high < max(opened, closed, low) or low > min(opened, closed, high):
            return None
        return {
            "time_utc": stamp,
            "open": opened,
            "high": high,
            "low": low,
            "close": closed,
            "is_open": bool(raw.get("isOpen", False)),
        }
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _fetch_bars(provider_symbol: str, interval: str) -> list[dict]:
    payload = _cached_get_json(
        f"/api/{provider_symbol}/ohlc",
        {"interval": interval, "limit": LIMITS[interval]},
        ttl=5 if interval in ("1m", "5m", "15m") else 15,
    )
    raw_bars = payload.get("bars")
    if not isinstance(raw_bars, list):
        raise ValueError("BiQuote OHLC response did not contain a bars array")

    bars = [bar for bar in (_valid_bar(item) for item in raw_bars if isinstance(item, dict)) if bar]
    # Provider examples are newest-first. Normalize and remove duplicate times.
    unique = {bar["time_utc"]: bar for bar in bars}
    return [unique[key] for key in sorted(unique)]


def _aggregate(bars: list[dict], base_interval: str, factor: int) -> list[dict]:
    """Build complete UTC-aligned candles; never fabricate missing base bars."""
    base_seconds = INTERVAL_SECONDS[base_interval]
    target_seconds = base_seconds * factor
    groups: dict[int, list[dict]] = {}
    for bar in bars:
        if bar["is_open"]:
            continue
        epoch = int(bar["time_utc"].timestamp())
        bucket = epoch - (epoch % target_seconds)
        groups.setdefault(bucket, []).append(bar)

    output = []
    for bucket, group in sorted(groups.items()):
        group.sort(key=lambda item: item["time_utc"])
        expected = [bucket + base_seconds * index for index in range(factor)]
        actual = [int(item["time_utc"].timestamp()) for item in group]
        if actual != expected:
            continue
        output.append({
            "time_utc": datetime.fromtimestamp(bucket, tz=timezone.utc),
            "open": group[0]["open"],
            "high": max(item["high"] for item in group),
            "low": min(item["low"] for item in group),
            "close": group[-1]["close"],
            "is_open": False,
        })
    return output


def _quote(provider_symbol: str) -> dict:
    payload = _cached_get_json(f"/api/{provider_symbol}", None, ttl=5)
    timestamp = _parse_time(payload.get("timestamp") or payload.get("lastQuoteAt"))
    age = payload.get("quoteAgeSeconds")
    if age is None:
        age = (datetime.now(timezone.utc) - timestamp).total_seconds()
    age = float(age)
    bid = float(payload.get("bid") or 0)
    ask = float(payload.get("ask") or 0)
    fresh = (
        math.isfinite(age)
        and -5 <= age <= QUOTE_MAX_AGE_SECONDS
        and math.isfinite(bid)
        and math.isfinite(ask)
        and bid > 0
        and ask >= bid
    )
    return {
        "quote": {
            "bid": bid,
            "ask": ask,
            "time_utc": timestamp,
        } if fresh else None,
        "quote_fresh": fresh,
        "quote_age_seconds": age,
        "market_state": str(payload.get("marketState") or "unknown").lower(),
        "quote_source": payload.get("source"),
    }


def fetch_biquote_chart(symbol: str, timeframe: str) -> dict | None:
    """Return reference chart data, or None on any provider/validation failure."""
    provider_symbol = PROVIDER_SYMBOLS.get(symbol)
    interval_config = PROVIDER_INTERVALS.get(timeframe)
    if not provider_symbol or not interval_config:
        return None

    try:
        provider_interval, aggregation_factor = interval_config
        base_bars = _fetch_bars(provider_symbol, provider_interval)
        candles = (
            _aggregate(base_bars, provider_interval, aggregation_factor)
            if aggregation_factor
            else base_bars
        )
        if len(candles) < 2:
            return None

        now = datetime.now(timezone.utc)
        target_seconds = INTERVAL_SECONDS[provider_interval] * (aggregation_factor or 1)
        latest_age = (now - candles[-1]["time_utc"]).total_seconds()
        candle_fresh = -60 <= latest_age <= max(300, target_seconds * 3)

        try:
            quote_data = _quote(provider_symbol)
        except (requests.RequestException, ValueError, TypeError, KeyError, OverflowError):
            quote_data = {
                "quote": None, "quote_fresh": False, "quote_age_seconds": None,
                "market_state": "unknown", "quote_source": None,
            }
        try:
            daily_candles = candles if timeframe == "D1" else _fetch_bars(provider_symbol, "1d")
        except (requests.RequestException, ValueError, TypeError, KeyError, OverflowError):
            daily_candles = []
        daily_closed = [bar for bar in daily_candles if not bar["is_open"]]

        return {
            "provider_symbol": provider_symbol,
            "candles": candles[-300:],
            "daily_candles": daily_closed[-10:],
            "candle_fresh": candle_fresh,
            **quote_data,
            "source": "BiQuote reference feed (not XM broker feed)",
        }
    except (requests.RequestException, ValueError, TypeError, KeyError, OverflowError):
        return None
