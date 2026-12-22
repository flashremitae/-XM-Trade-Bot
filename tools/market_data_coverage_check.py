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
USER_AGENT = "XM-Trade-Bot-read-only-market-data-audit/1.0"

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


def check_quote(base_url, symbol):
    result = get_json(f"{base_url}/api/{symbol}?allowStale=false")
    item = first_dict(result.get("data"))
    bid = item.get("bid")
    ask = item.get("ask")
    mid = item.get("mid")
    timestamp = item.get("timestamp") or item.get("time") or item.get("timeUtc")
    valid = result["ok"] and (mid is not None or (bid is not None and ask is not None))
    return {
        "available": bool(valid),
        "http_status": result["http_status"],
        "elapsed_ms": result["elapsed_ms"],
        "bid_present": bid is not None,
        "ask_present": ask is not None,
        "mid_present": mid is not None,
        "timestamp": timestamp,
        "error": None if valid else result["error"],
    }


def check_candles(base_url, symbol, interval):
    query = urlencode({"interval": interval, "limit": 120})
    result = get_json(f"{base_url}/api/{symbol}/ohlc?{query}")
    bars = extract_bars(result.get("data"))
    closed_bars = [bar for bar in bars if isinstance(bar, dict) and not bar.get("isOpen", False)]
    valid = result["ok"] and len(closed_bars) >= 60
    return {
        "available": bool(valid),
        "http_status": result["http_status"],
        "bar_count": len(bars),
        "closed_bar_count": len(closed_bars),
        "latest_bar_time": (closed_bars[-1].get("openTime") if closed_bars else None),
        "error": None if result["ok"] else result["error"],
    }


def check_symbol(base_url, internal_symbol, candidates):
    candidate_results = []
    for candidate in candidates:
        quote = check_quote(base_url, candidate)
        # A stale/closed-market quote is not treated as live. Candle history is
        # still tested independently so closed markets can retain chart history.
        candle_tests = {
            interval: check_candles(base_url, candidate, interval)
            for interval in PROVIDER_INTERVALS
        }
        candidate_results.append({
            "provider_symbol": candidate,
            "quote": quote,
            "candles": candle_tests,
        })
        if quote["available"] or any(x["available"] for x in candle_tests.values()):
            break
    chosen = candidate_results[-1]
    return {
        "xm_internal_symbol": internal_symbol,
        "candidates_tested": candidate_results,
        "candidate_with_most_data": chosen["provider_symbol"],
        "mapping_confirmed": False,
        "note": "Name/data availability is not proof of XM contract equivalence.",
    }


def check_forex_sample(base_url):
    results = {}
    for symbol in FOREX_SAMPLE:
        results[symbol] = {
            "quote": check_quote(base_url, symbol),
            "candles": {
                interval: check_candles(base_url, symbol, interval)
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

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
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
        result = check_symbol(base_url, internal_symbol, candidates)
        report["existing_instruments"][internal_symbol] = result
        best = result["candidates_tested"][-1]
        quote_ok = best["quote"]["available"]
        frames = [tf for tf, data in best["candles"].items() if data["available"]]
        print(f"{internal_symbol:12} -> {best['provider_symbol']:12} quote={'YES' if quote_ok else 'NO ':3} candles={','.join(frames) if frames else 'NONE'}")

    if not args.skip_forex_sample:
        print("\nFuture forex major-pair sample:")
        report["future_forex_major_sample"] = check_forex_sample(base_url)
        for symbol, data in report["future_forex_major_sample"].items():
            frames = [tf for tf, item in data["candles"].items() if item["available"]]
            print(f"{symbol:12} quote={'YES' if data['quote']['available'] else 'NO ':3} candles={','.join(frames) if frames else 'NONE'}")

    output = Path(args.output)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nFull report saved to: {output.resolve()}")
    print("Audit complete. Review symbol mappings and XM price differences before integration.")


if __name__ == "__main__":
    main()
