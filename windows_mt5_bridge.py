
"""
XM MT5 Windows Read-Only Market Data Bridge

Required environment variables:
    XM_BOT_API_URL
    MT5_BRIDGE_TOKEN

Safety:
    - XM demo account only.
    - Market data collection only.
    - No broker order execution.
"""

import os
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests


# ==================================================
# CONFIGURATION
# ==================================================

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

CYCLE_INTERVAL_SECONDS = 15

QUOTE_TIMEOUT = (5, 30)
CANDLE_TIMEOUT = (5, 60)


# ==================================================
# UTC TIMESTAMP
# ==================================================

def utc_from_epoch(seconds):
    return datetime.fromtimestamp(
        int(seconds),
        tz=timezone.utc,
    ).isoformat()


# ==================================================
# API UPLOAD
# ==================================================

def upload_batch(session, endpoint, payload, label, timeout):

    try:
        response = session.post(
            API_URL + endpoint,
            json=payload,
            timeout=timeout,
        )

        # Print server response BEFORE raising HTTP errors.
        print(
            f"{label} SERVER RESPONSE:",
            response.status_code,
            response.text[:3000],
        )

        response.raise_for_status()

        return True

    except requests.exceptions.HTTPError as exc:

        print(
            f"{label} HTTP ERROR:",
            exc.response.status_code,
            exc.response.text[:3000],
        )

        return False

    except requests.exceptions.RequestException as exc:

        print(
            f"{label} NETWORK ERROR:",
            str(exc),
        )

        return False


# ==================================================
# COLLECT MARKET DATA
# ==================================================

def collect_market_data():

    quotes = []
    series = []

    for symbol in SYMBOLS:

        if not mt5.symbol_select(symbol, True):
            print(f"SYMBOL UNAVAILABLE: {symbol}")
            continue

        # ------------------------------
        # LIVE QUOTE
        # ------------------------------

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
                "time_utc": utc_from_epoch(tick.time),
            })

        # ------------------------------
        # CLOSED CANDLES
        # ------------------------------

        for label, timeframe in TIMEFRAMES.items():

            try:

                rates = mt5.copy_rates_from_pos(
                    symbol,
                    timeframe,
                    0,
                    260 if label in ("H1", "H4", "H8", "D1") else 120,
                )

            except Exception as exc:

                print(
                    f"CANDLE ERROR {symbol} {label}: {exc}"
                )

                continue

            minimum_raw_bars = 2 if label == "D1" else 61
            if rates is None or len(rates) < minimum_raw_bars:
                print(
                    f"INSUFFICIENT HISTORY: {symbol} {label}"
                )
                continue

            # Exclude the currently forming candle.
            rates = rates[:-1][-100:]

            candles = []

            for row in rates:

                candles.append({
                    "time_utc": utc_from_epoch(row["time"]),
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                })

            minimum_closed_candles = 1 if label == "D1" else 50
            if len(candles) < minimum_closed_candles:
                continue

            series.append({
                "symbol": symbol,
                "timeframe": label,
                "candles": candles,
            })

    return quotes, series


# ==================================================
# MAIN
# ==================================================

def main():

    if not API_URL or not BRIDGE_TOKEN:

        raise SystemExit(
            "ERROR: Set XM_BOT_API_URL and MT5_BRIDGE_TOKEN."
        )

    if not mt5.initialize(
        path=TERMINAL_PATH,
        timeout=60000,
    ):

        raise SystemExit(
            f"MT5 INITIALIZATION FAILED: {mt5.last_error()}"
        )

    account = mt5.account_info()

    if (
        account is None
        or account.server != SERVER
        or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
    ):

        mt5.shutdown()

        raise SystemExit(
            "SAFETY ERROR: Expected XM demo account "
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
        "Authorization": f"Bearer {BRIDGE_TOKEN}",
        "Content-Type": "application/json",
    })

    try:

        while True:

            cycle_started = datetime.now(timezone.utc)

            try:

                quotes, series = collect_market_data()

                # --------------------------
                # UPLOAD QUOTES
                # --------------------------

                if quotes:

                    btc_quote = next(
                        (
                            q for q in quotes
                            if q["symbol"] == "BTCUSD"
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

                else:

                    print("NO VALID QUOTES COLLECTED")

                # --------------------------
                # UPLOAD CANDLES
                # --------------------------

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

                else:

                    print("NO VALID CANDLE SERIES COLLECTED")

                print(
                    f"{cycle_started.isoformat()} | "
                    f"quotes={len(quotes)} | "
                    f"candle_series={len(series)}"
                )

            except Exception as exc:

                print(
                    f"UNEXPECTED CYCLE ERROR: {exc}"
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

      
