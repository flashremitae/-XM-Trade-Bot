
"""
Windows XM MT5 read-only market-data bridge.

Required environment variables:
    XM_BOT_API_URL
    MT5_BRIDGE_TOKEN

Safety:
    - XM demo account only.
    - Read-only market data.
    - No broker order execution.
"""

import os
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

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
]

TIMEFRAMES = {
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
    "D1": mt5.TIMEFRAME_D1,
}

# Observed two-hour difference between XM tick timestamps
# and the Render server clock. Applied to quotes only.
QUOTE_TIMESTAMP_OFFSET_SECONDS = 7200

CYCLE_INTERVAL_SECONDS = 15

QUOTE_TIMEOUT = (5, 30)
CANDLE_TIMEOUT = (5, 60)


# --------------------------------------------------
# TIMESTAMP CONVERSION
# --------------------------------------------------

def utc_from_epoch(seconds):
    """Convert candle Unix timestamp directly to UTC."""
    return datetime.fromtimestamp(
        int(seconds),
        tz=timezone.utc,
    ).isoformat()


def quote_utc_from_epoch(seconds):
    """Correct the observed XM quote timestamp offset."""
    corrected_seconds = int(seconds) - QUOTE_TIMESTAMP_OFFSET_SECONDS

    return datetime.fromtimestamp(
        corrected_seconds,
        tz=timezone.utc,
    ).isoformat()


# --------------------------------------------------
# API UPLOAD
# --------------------------------------------------

def upload_batch(session, endpoint, payload, label, timeout):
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
            f"bridge will retry next cycle: {exc}"
        )
        return False


# --------------------------------------------------
# MARKET DATA COLLECTION
# --------------------------------------------------

def collect_market_data():
    quotes = []
    series = []

    for symbol in SYMBOLS:

        if not mt5.symbol_select(symbol, True):
            print(f"Symbol unavailable: {symbol}")
            continue

        # Collect live quote.
        tick = mt5.symbol_info_tick(symbol)

        if (
            tick is not None
            and tick.time
            and tick.bid > 0
            and tick.ask >= tick.bid
        ):
            quotes.append({
                "symbol": symbol,
                "bid": float(tick.bid),
                "ask": float(tick.ask),
                "time_utc": quote_utc_from_epoch(tick.time),
            })

        # Collect closed candles.
        for label, timeframe in TIMEFRAMES.items():

            try:
                requested_bars = 260 if label == "H1" else 120

                rates = mt5.copy_rates_from_pos(
                    symbol,
                    timeframe,
                    0,
                    requested_bars,
                )

            except Exception as exc:
                print(
                    f"Candle collection failed for "
                    f"{symbol} {label}: {exc}"
                )
                continue

            if rates is None or len(rates) < 61:
                print(
                    f"Insufficient candle history: "
                    f"{symbol} {label}"
                )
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


# --------------------------------------------------
# MAIN
# --------------------------------------------------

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
        "Read-only bridge connected to XM demo server:",
        account.server,
    )

    print("Broker order execution: DISABLED")
    print("Starting market-data collection...")

    session = requests.Session()

    session.headers.update({
        "Authorization": f"Bearer {BRIDGE_TOKEN}"
    })

    try:

        while True:

            cycle_started = datetime.now(timezone.utc)

            try:

                quotes, series = collect_market_data()

                # Upload quotes.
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

                # Upload candles.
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
