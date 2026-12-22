
"""
Windows XM MT5 read-only bridge.
Run this on the Windows PC where the XM MT5 desktop terminal is logged in.

Required environment variables:
    XM_BOT_API_URL
    MT5_BRIDGE_TOKEN

Safety:
    - Demo account only.
    - Read-only market data.
    - No broker order functions are imported or called.
"""

import os
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests


TERMINAL_PATH = os.getenv(
    "MT5_TERMINAL_PATH",
    r"C:\Program Files\MetaTrader 5\terminal64.exe",
)

API_URL = os.getenv("XM_BOT_API_URL", "").rstrip("/")
BRIDGE_TOKEN = os.getenv("MT5_BRIDGE_TOKEN", "")

SERVER = "XMGlobalMU-MT5 2"

SYMBOLS = [
    "GOLD",
    "SILVER",
    "BTCUSD",
    "ETHUSD",
    "GER40Cash",
    "US100Cash",
    "US30Cash",
    "US500Cash",
    "NETH25Cash",
    "OILCash",
]

TIMEFRAMES = {
    "M1": mt5.TIMEFRAME_M1,
    "M3": mt5.TIMEFRAME_M3,
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1,
    "H2": mt5.TIMEFRAME_H2,
    "H4": mt5.TIMEFRAME_H4,
    "H8": mt5.TIMEFRAME_H8,
    "D1": mt5.TIMEFRAME_D1,
}

HEADERS = {
    "Authorization": f"Bearer {BRIDGE_TOKEN}"
}

CYCLE_INTERVAL_SECONDS = 15
QUOTE_TIMEOUT = (5, 30)
CANDLE_TIMEOUT = (5, 60)


def utc_from_epoch(seconds):
    return datetime.fromtimestamp(
        int(seconds),
        tz=timezone.utc,
    ).isoformat()


def upload_batch(session, endpoint, payload, label, timeout):
    """
    Upload one batch without allowing temporary network/API
    failures to terminate the bridge.
    Failed batches will be attempted again in the next cycle.
    """
    try:
        response = session.post(
            API_URL + endpoint,
            json=payload,
            timeout=timeout,
        )

        print(
            f"{label} SERVER RESPONSE:",
            response.status_code,
            response.text[:1000],
        )

        response.raise_for_status()
        return True

    except requests.exceptions.RequestException as exc:
        print(
            f"{label} upload failed; "
            f"bridge will continue and retry next cycle: {exc}"
        )
        return False


def collect_market_data():
    quotes = []
    series = []

    for symbol in SYMBOLS:
        if not mt5.symbol_select(symbol, True):
            print(f"Symbol unavailable: {symbol}")
            continue

        tick = mt5.symbol_info_tick(symbol)

        if (
            tick
            and tick.time
            and tick.bid > 0
            and tick.ask >= tick.bid
        ):
            quotes.append({
                "symbol": symbol,
                "bid": float(tick.bid),
                "ask": float(tick.ask),
                "time_utc": utc_from_epoch(tick.time),
            })

        for label, timeframe in TIMEFRAMES.items():
            try:
                rates = mt5.copy_rates_from_pos(
                    symbol,
                    timeframe,
                    0,
                    260 if label == "H1" else 120,
                )
            except Exception as exc:
                print(
                    f"Candle collection failed for "
                    f"{symbol} {label}: {exc}"
                )
                continue

            # Skip unavailable or insufficient history.
            if rates is None or len(rates) < 61:
                continue

            # Exclude the currently forming candle.
            rates = rates[:-1][-100:]

            candles = [
                {
                    "time_utc": utc_from_epoch(row["time"]),
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                }
                for row in rates
            ]

            series.append({
                "symbol": symbol,
                "timeframe": label,
                "candles": candles,
            })

    return quotes, series


def main():
    if not API_URL or not BRIDGE_TOKEN:
        raise SystemExit(
            "Set XM_BOT_API_URL and MT5_BRIDGE_TOKEN "
            "before starting the bridge."
        )

    if not mt5.initialize(
        path=TERMINAL_PATH,
        timeout=60000,
    ):
        raise SystemExit(
            f"MT5 initialize failed: {mt5.last_error()}"
        )

    account = mt5.account_info()

    if (
        account is None
        or account.server != SERVER
        or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
    ):
        mt5.shutdown()
        raise SystemExit(
            "Safety check failed: expected the XM demo account "
            "on XMGlobalMU-MT5 2."
        )

    print(
        f"Read-only bridge connected to XM demo server: "
        f"{account.server}"
    )
    print("Broker order execution: DISABLED")
    print("Starting market-data collection...")

    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        while True:
            cycle_started = datetime.now(timezone.utc)

            try:
                quotes, series = collect_market_data()

                if quotes:
                    btc_quote = next(
                        (
                            quote
                            for quote in quotes
                            if quote["symbol"] == "BTCUSD"
                        ),
                        "NOT FOUND",
                    )

                    print("OUTGOING BTCUSD:", btc_quote)

                    upload_batch(
                        session=session,
                        endpoint="/internal/mt5/quotes",
                        payload={
                            "environment": "demo",
                            "broker_server": SERVER,
                            "quotes": quotes,
                        },
                        label="QUOTE",
                        timeout=QUOTE_TIMEOUT,
                    )

                if series:
                    upload_batch(
                        session=session,
                        endpoint="/internal/mt5/candles",
                        payload={
                            "environment": "demo",
                            "broker_server": SERVER,
                            "series": series,
                        },
                        label="CANDLE",
                        timeout=CANDLE_TIMEOUT,
                    )

                print(
                    f"{cycle_started.isoformat()} | "
                    f"quotes={len(quotes)} | "
                    f"candle_series={len(series)}"
                )

            except Exception as exc:
                print(
                    f"Unexpected cycle error: {exc}. "
                    "Bridge will continue."
                )

            time.sleep(CYCLE_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print("Stopping read-only bridge.")

    finally:
        session.close()
        mt5.shutdown()
        print("MT5 connection closed.")


if __name__ == "__main__":
    main()
