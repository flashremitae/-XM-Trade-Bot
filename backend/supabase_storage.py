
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
        missing = []
        if not url:
            missing.append("SUPABASE_URL")
        if not key:
            missing.append("SUPABASE_SERVICE_ROLE_KEY")
        logger.error("Candle storage configuration is missing: %s.", ", ".join(missing))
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
        timeout=(5, 20),
    )

    response.raise_for_status()

    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError("Supabase candle response was not a JSON array")

    candles = []

    for row in reversed(payload):
        if not isinstance(row, dict):
            raise ValueError("Supabase candle row was not an object")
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



def load_candles_before(symbol, timeframe, before, limit=300):
    """Load an older page of stored XM candles, strictly before a UTC timestamp."""
    config = _config()
    if not config:
        return None
    url, key = config
    response = requests.get(
        f"{url}{TABLE_URL}",
        headers=_headers(key),
        params={
            "select": "symbol,timeframe,candle_time,open,high,low,close",
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "candle_time": f"lt.{before.astimezone(timezone.utc).isoformat()}",
            "order": "candle_time.desc",
            "limit": str(max(1, min(int(limit), 500))),
        },
        timeout=(5, 20),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError("Supabase candle history response was not a JSON array")
    candles = []
    for row in reversed(payload):
        timestamp = datetime.fromisoformat(row["candle_time"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("Database candle timestamp has no timezone")
        candles.append({
            "time_utc": timestamp.astimezone(timezone.utc),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
        })
    return candles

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

    logger.warning(
        "Supabase candle restore querying %s series with up to %s workers.",
        len(pairs),
        min(MAX_RESTORE_WORKERS, len(pairs)),
    )

    try:
        worker_count = min(MAX_RESTORE_WORKERS, len(pairs))

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = {
                executor.submit(
                    _load_one_series, url, key, symbol, timeframe, limit
                ): (symbol, timeframe)
                for symbol, timeframe in pairs
            }

            for future, pair in futures.items():
                try:
                    symbol, timeframe, candles = future.result()
                    restored[symbol][timeframe] = candles
                except requests.RequestException as exc:
                    logger.error(
                        "Supabase candle restore request failed for %s/%s: %s",
                        pair[0],
                        pair[1],
                        type(exc).__name__,
                    )
                    raise
                except Exception as exc:
                    logger.exception(
                        "Supabase candle restore data/task failure for %s/%s (%s).",
                        pair[0],
                        pair[1],
                        type(exc).__name__,
                    )
                    raise

        candle_count = sum(
            len(candles)
            for frames in restored.values()
            for candles in frames.values()
        )
        logger.warning(
            "Supabase candle restore query finished: %s series checked, %s candles returned.",
            len(pairs),
            candle_count,
        )
        return restored

    except requests.RequestException as exc:
        _log_request_error("Supabase candle restore", exc)
        return None

    except Exception as exc:
        logger.exception(
            "Supabase candle restore stopped after an unexpected error (%s).",
            type(exc).__name__,
        )
        return None
