
import logging
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

logger = logging.getLogger(__name__)

TABLE_URL = "/rest/v1/market_candles"
MAX_RESTORE_WORKERS = 10


def _config():
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    if not url or not key:
        return None

    return url, key


def _headers(key):
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }


def _log_request_error(operation, exc):
    response = getattr(exc, "response", None)

    if response is not None:
        logger.error(
            "%s failed: HTTP %s; response: %s",
            operation,
            response.status_code,
            response.text[:500],
        )
    else:
        logger.error(
            "%s failed: %s",
            operation,
            str(exc)[:500],
        )


def save_candle_batch(series_items):
    if not series_items:
        return True

    config = _config()

    if not config:
        logger.error("Candle persistence is not configured.")
        return False

    url, key = config
    rows = []

    for item in series_items:
        for candle in item["candles"]:
            rows.append({
                "symbol": item["symbol"],
                "timeframe": item["timeframe"],
                "candle_time": candle["time_utc"].isoformat(),
                "open": candle["open"],
                "high": candle["high"],
                "low": candle["low"],
                "close": candle["close"],
                "source": "XM MT5 demo",
            })

    if not rows:
        return True

    try:
        response = requests.post(
            f"{url}{TABLE_URL}?on_conflict=symbol,timeframe,candle_time",
            headers=_headers(key),
            json=rows,
            timeout=60,
        )
        response.raise_for_status()
        return True

    except requests.RequestException as exc:
        _log_request_error("Supabase candle batch save", exc)
        return False


def save_candles(symbol, timeframe, candles):
    return save_candle_batch([{
        "symbol": symbol,
        "timeframe": timeframe,
        "candles": candles,
    }])


def _load_one_series(url, key, symbol, timeframe, limit):
    response = requests.get(
        f"{url}{TABLE_URL}",
        headers=_headers(key),
        params={
            "select": "symbol,timeframe,candle_time,open,high,low,close",
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "order": "candle_time.desc",
            "limit": str(limit),
        },
        timeout=20,
    )

    response.raise_for_status()

    candles = []

    for row in reversed(response.json()):
        timestamp = datetime.fromisoformat(
            row["candle_time"].replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            raise ValueError(
                "Database candle timestamp has no timezone"
            )

        timestamp = timestamp.astimezone(timezone.utc)

        candles.append({
            "time_utc": timestamp,
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
        })

    return symbol, timeframe, candles


def load_candles(symbols, timeframes, limit=300):
    config = _config()

    if not config:
        logger.error("Candle persistence is not configured.")
        return None

    if limit < 1:
        raise ValueError("Candle restore limit must be positive")

    url, key = config

    pairs = [
        (symbol, timeframe)
        for symbol in symbols
        for timeframe in timeframes
    ]

    restored = defaultdict(lambda: defaultdict(list))

    if not pairs:
        return restored

    try:
        worker_count = min(MAX_RESTORE_WORKERS, len(pairs))

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            results = executor.map(
                lambda pair: _load_one_series(
                    url, key, pair[0], pair[1], limit
                ),
                pairs,
            )

            for symbol, timeframe, candles in results:
                restored[symbol][timeframe] = candles

        return restored

    except requests.RequestException as exc:
        _log_request_error("Supabase candle restore", exc)
        return None

    except (ValueError, KeyError, TypeError) as exc:
        logger.error(
            "Supabase candle restore data error: %s",
            str(exc)[:500],
        )
        return None
