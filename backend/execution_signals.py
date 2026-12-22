"""Freshness metadata for read-only execution candidate discovery.

This module never places or modifies orders. A Windows MT5 worker must
re-check timestamps and the account/risk policy locally before any future
demo-only execution implementation.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any


def attach_execution_freshness(
    signals: list[dict[str, Any]],
    quotes: dict[str, dict[str, Any]],
    *,
    now: datetime,
    timeframe_max_age: dict[str, int],
    quote_max_age_seconds: int,
) -> list[dict[str, Any]]:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    current = now.astimezone(timezone.utc)
    for signal in signals:
        symbol = signal.get("symbol")
        timeframe = signal.get("timeframe")
        candles = signal.get("_candles") or []
        candle_time = candles[-1].get("time_utc") if candles else None
        quote = quotes.get(symbol) or {}
        quote_time = quote.get("time_utc")

        candle_age = None
        if isinstance(candle_time, datetime) and candle_time.tzinfo is not None:
            candle_age = (current - candle_time.astimezone(timezone.utc)).total_seconds()

        quote_age = None
        if isinstance(quote_time, datetime) and quote_time.tzinfo is not None:
            quote_age = (current - quote_time.astimezone(timezone.utc)).total_seconds()

        candle_limit = timeframe_max_age.get(timeframe)
        candle_fresh = (
            candle_age is not None
            and candle_limit is not None
            and 0 <= candle_age <= candle_limit
        )
        quote_fresh = (
            quote_age is not None
            and 0 <= quote_age <= quote_max_age_seconds
            and isinstance(quote.get("bid"), (int, float))
            and isinstance(quote.get("ask"), (int, float))
            and math.isfinite(quote["bid"])
            and math.isfinite(quote["ask"])
            and quote["bid"] > 0
            and quote["ask"] >= quote["bid"]
        )

        signal.update({
            "data_fresh": bool(candle_fresh and quote_fresh),
            "candle_time_utc": candle_time.isoformat() if candle_time else None,
            "candle_age_seconds": round(candle_age, 3) if candle_age is not None else None,
            "max_candle_age_seconds": candle_limit,
            "quote_fresh": bool(quote_fresh),
            "quote_time_utc": quote_time.isoformat() if quote_time else None,
            "quote_age_seconds": round(quote_age, 3) if quote_age is not None else None,
            "quote_max_age_seconds": quote_max_age_seconds,
            "signal_generated_at": current.isoformat(),
            "execution_candidate": bool(
                signal.get("status") in ("CONFIRMED_BUY_SETUP", "CONFIRMED_SELL_SETUP")
                and signal.get("direction") in ("BUY", "SELL")
                and candle_fresh
                and quote_fresh
            ),
        })
        signal.pop("_candles", None)

    return signals
