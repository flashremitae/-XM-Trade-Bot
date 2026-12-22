#!/usr/bin/env python3
"""
Read-only BiQuote coverage audit for the XM Trade Bot instrument list.

- Uses only Python's standard library.
- Makes public GET requests; no API key or account credentials.
- Does not write to the trading backend, Supabase, or XM.
- Does not place, modify, or close trades.
- Writes a local JSON report and prints a concise coverage table.

Run:
    python tools/market_data_coverage_check.py
    python tools/market_data_coverage_check.py --base-url https://biquote.io

The provider's prices are indicative and must be compared with XM before
being used for execution decisions. See docs/MARKET_DATA_PROVIDER_AUDIT.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "https://biquote.io"
TIMEOUT_SECONDS = 12
USER_AGENT = "XM-Trade-Bot-read-only-market-data-audit/1.1"
QUOTE_MAX_AGE_SECONDS = 120
INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}
CANDLE_AGE_MULTIPLIER = 3
CANDLE_AGE_FLOOR_SECONDS = 300
FUTURE_TIMESTAMP_TOLERANCE_SECONDS = 60

# These are hypotheses to test, not asserted XM/provider equivalences.
INSTRUMENTS = {
    "GOLD": ["XAUUSD"],
    "SILVER": ["XAGUSD"],
    "BTCUSD": ["BTCUSD"],
    "ETHUSD": ["ETHUSD"],
    "GER40Cash": ["DE30", "GER40", "DAX40"],
    "US100Cash": ["USTEC", "US100", "NAS100"],
    "US30Cash": ["US30", "US30Cash", "DJ30"],
    "US500Cash": ["US500", "US500Cash", "SPX500"],
    "NETH25Cash": ["NETH25Cash", "NETH25", "AEX25", "NL25", "AEX"],
    "OILCash": ["USOIL", "WTI", "XTIUSD"],
}

# Provider documentation currently lists these candle intervals.
PROVIDER_INTERVALS = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]

# Initial major-pair sample for checking future forex expansion.
FOREX_SAMPLE = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
    "AUDUSD", "USDCAD", "NZDUSD",
]


def get_json(url: str):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    started = time.monotonic()
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read()
            elapsed_ms = round((time.monotonic() - started) * 1000)
            return {
                "ok": 200 <= response.status < 300,
                "http_status": response.status,
                "elapsed_ms": elapsed_ms,
                "data": json.loads(raw.decode("utf-8")),
                "error": None,
            }
    except HTTPError as exc:
        body = exc.read(1000).decode("utf-8", errors="replace")
        return {"ok": False, "http_status": exc.code, "elapsed_ms": None,
                "data": None, "error": body or str(exc)}
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return {"ok": False, "http_status": None, "elapsed_ms": None,
                "data": None, "error": f"{type(exc).__name__}: {exc}"}


def first_dict(value):
    if isinstance(value, dict):
        for key in ("data", "tick", "result", "item"):
            nested = value.get(key)
            if isinstance(nested, dict):
                return nested
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def extract_bars(payload):
    if not isinstance(payload, dict):
        return []
    for key in ("bars", "data", "candles", "items", "result"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            for nested_key in ("bars", "data", "candles", "items"):
                nested = value.get(nested_key)
                if isinstance(nested, list):
                    return nested
    return []


def parse_timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def age_seconds(value, now):
    parsed = parse_timestamp(value)
    return None if parsed is None else round((now - parsed).total_seconds(), 1)


def check_quote(base_url, symbol, now):
    result = get_json(f"{base_url}/api/{symbol}?allowStale=false")
    item = first_dict(result.get("data"))
    bid, ask, mid = item.get("bid"), item.get("ask"), item.get("mid")
    timestamp = item.get("timestamp") or item.get("time") or item.get("timeUtc")
    age = age_seconds(timestamp, now)
    price_ok = mid is not None or (bid is not None and ask is not None)
    fresh = age is not None and -FUTURE_TIMESTAMP_TOLERANCE_SECONDS <= age <= QUOTE_MAX_AGE_SECONDS
    return {
        "available": bool(result["ok"] and price_ok),
        "fresh": bool(result["ok"] and price_ok and fresh),
        "age_seconds": age,
        "max_age_seconds": QUOTE_MAX_AGE_SECONDS,
        "http_status": result["http_status"],
        "elapsed_ms": result["elapsed_ms"],
        "bid_present": bid is not None,
        "ask_present": ask is not None,
        "mid_present": mid is not None,
        "timestamp": timestamp,
        "error": None if result["ok"] else result["error"],
    }


def check_candles(base_url, symbol, interval, now):
    query = urlencode({"interval": interval, "limit": 120})
    result = get_json(f"{base_url}/api/{symbol}/ohlc?{query}")
    bars = extract_bars(result.get("data"))
    closed_from_api = [bar for bar in bars if isinstance(bar, dict) and not bar.get("isOpen", False)]
    parsed_times = [parse_timestamp(bar.get("openTime")) for bar in closed_from_api]
    valid_pairs = [(stamp, bar) for stamp, bar in zip(parsed_times, closed_from_api) if stamp is not None]
    all_times_valid = len(valid_pairs) == len(closed_from_api)

    # BiQuote currently returns newest-first. Detect source order, then normalize
    # to oldest-first before freshness, gap, and integrity calculations.
    if len(parsed_times) > 1 and all(t is not None for t in parsed_times):
        if all(parsed_times[i] > parsed_times[i + 1] for i in range(len(parsed_times) - 1)):
            provider_order = "newest_first"
        elif all(parsed_times[i] < parsed_times[i + 1] for i in range(len(parsed_times) - 1)):
            provider_order = "oldest_first"
        else:
            provider_order = "mixed"
    else:
        provider_order = "unknown"

    valid_pairs.sort(key=lambda pair: pair[0])
    closed = [bar for _, bar in valid_pairs]
    sorted_times = [stamp for stamp, _ in valid_pairs]
    duplicate_count = len(sorted_times) - len(set(sorted_times))
    ordered = all_times_valid and all(sorted_times[i] < sorted_times[i + 1] for i in range(len(sorted_times) - 1))

    invalid_ohlc = 0
    for bar in closed:
        try:
            o, h, low, c = (float(bar[k]) for k in ("open", "high", "low", "close"))
            if not all(x == x and abs(x) != float("inf") for x in (o, h, low, c)):
                raise ValueError("non-finite")
            if h < max(o, c, low) or low > min(o, c, h):
                raise ValueError("inconsistent")
        except (KeyError, TypeError, ValueError):
            invalid_ohlc += 1

    latest = closed[-1].get("openTime") if closed else None
    age = age_seconds(latest, now)
    max_age = max(CANDLE_AGE_FLOOR_SECONDS, INTERVAL_SECONDS[interval] * CANDLE_AGE_MULTIPLIER)
    fresh = age is not None and -FUTURE_TIMESTAMP_TOLERANCE_SECONDS <= age <= max_age

    gaps = []
    valid_times = [t for t in parsed_times if t is not None]
    for left, right in zip(valid_times, valid_times[1:]):
        seconds = (right - left).total_seconds()
        if seconds > INTERVAL_SECONDS[interval] * 1.5:
            gaps.append(seconds)

    integrity_ok = ordered and duplicate_count == 0 and invalid_ohlc == 0
    return {
        "available": bool(result["ok"] and len(closed) >= 60),
        "fresh": bool(result["ok"] and fresh),
        "age_seconds": age,
        "max_age_seconds": max_age,
        "freshness_status": "fresh" if fresh else "stale_or_unknown",
        "http_status": result["http_status"],
        "bar_count": len(bars),
        "closed_bar_count": len(closed),
        "latest_bar_time": latest,
        "provider_bar_order": provider_order,
        "chronological_order_ok": ordered,
        "duplicate_timestamp_count": duplicate_count,
        "invalid_ohlc_count": invalid_ohlc,
        "integrity_ok": integrity_ok,
        "large_gap_count": len(gaps),
        "largest_gap_seconds": round(max(gaps), 1) if gaps else 0,
        "error": None if result["ok"] else result["error"],
    }


def check_symbol(base_url, internal_symbol, candidates, now):
    candidate_results = []
    for candidate in candidates:
        quote = check_quote(base_url, candidate, now)
        candles = {
            interval: check_candles(base_url, candidate, interval, now)
            for interval in PROVIDER_INTERVALS
        }
        candidate_results.append({
            "provider_symbol": candidate,
            "quote": quote,
            "candles": candles,
        })

    def score(item):
        return (
            int(item["quote"]["fresh"]),
            sum(int(c["fresh"] and c["integrity_ok"]) for c in item["candles"].values()),
            sum(int(c["available"]) for c in item["candles"].values()),
        )

    chosen = max(candidate_results, key=score)
    return {
        "xm_internal_symbol": internal_symbol,
        "candidates_tested": candidate_results,
        "candidate_with_most_data": chosen["provider_symbol"],
        "mapping_confirmed": False,
        "note": "All aliases tested; selection ranks freshness/history only and does not prove XM contract equivalence.",
    }


def check_forex_sample(base_url, now):
    results = {}
    for symbol in FOREX_SAMPLE:
        results[symbol] = {
            "quote": check_quote(base_url, symbol, now),
            "candles": {
                interval: check_candles(base_url, symbol, interval, now)
                for interval in PROVIDER_INTERVALS
            },
        }
    return results


def main():
    parser = argparse.ArgumentParser(description="Read-only market-data coverage audit")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--output", default="market-data-coverage-report.json")
    parser.add_argument("--skip-forex-sample", action="store_true")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    run_started = datetime.now(timezone.utc)
    report = {
        "generated_at_utc": run_started.isoformat(),
        "freshness_policy": {"quote_max_age_seconds": QUOTE_MAX_AGE_SECONDS, "candle_max_age": "max(300 seconds, 3 x interval)", "future_timestamp_tolerance_seconds": FUTURE_TIMESTAMP_TOLERANCE_SECONDS},
        "provider": "BiQuote",
        "base_url": base_url,
        "read_only": True,
        "trade_execution": "not accessed",
        "note": "A successful API response does not establish XM price/contract equivalence or execution suitability.",
        "provider_intervals_tested": PROVIDER_INTERVALS,
        "existing_instruments": {},
        "future_forex_major_sample": {},
    }

    print("BiQuote read-only coverage audit")
    print(f"Provider: {base_url}")
    print("No XM account, trading backend, database, or order endpoint is accessed.\n")

    for internal_symbol, candidates in INSTRUMENTS.items():
        result = check_symbol(base_url, internal_symbol, candidates, run_started)
        report["existing_instruments"][internal_symbol] = result
        best = next(x for x in result["candidates_tested"] if x["provider_symbol"] == result["candidate_with_most_data"])
        quote_ok = best["quote"]["available"]
        frames = [tf for tf, data in best["candles"].items() if data["available"]]
        print(f"{internal_symbol:12} -> {best['provider_symbol']:12} quote={'YES' if quote_ok else 'NO ':3} candles={','.join(frames) if frames else 'NONE'}")

    if not args.skip_forex_sample:
        print("\nFuture forex major-pair sample:")
        report["future_forex_major_sample"] = check_forex_sample(base_url, run_started)
        for symbol, data in report["future_forex_major_sample"].items():
            frames = [tf for tf, item in data["candles"].items() if item["available"]]
            print(f"{symbol:12} quote={'YES' if data['quote']['available'] else 'NO ':3} candles={','.join(frames) if frames else 'NONE'}")

    output = Path(args.output)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nFull report saved to: {output.resolve()}")
    print("Audit complete. Review symbol mappings and XM price differences before integration.")


if __name__ == "__main__":
    main()
