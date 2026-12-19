"""
Read-only XM MT5 demo market-data bridge.
Requires a Windows PC/VPS with the XM MT5 desktop terminal already logged in.
This script never sends, modifies, or closes orders.
"""
import os
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests

API_URL = os.environ["XM_BOT_API_URL"].rstrip("/")
BRIDGE_TOKEN = os.environ["MT5_BRIDGE_TOKEN"]
EXPECTED_SERVER = "XMGlobalMU-MT5 2"
SYMBOLS = ("GOLD", "BTCUSD")
POLL_SECONDS = 2
CANDLE_REFRESH_SECONDS = 60
CANDLE_COUNT = 100


def main():
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")

    account = mt5.account_info()
    if account is None:
        raise RuntimeError("No MT5 account is logged in to the desktop terminal.")
    if account.server != EXPECTED_SERVER:
        raise RuntimeError(f"Wrong MT5 server: {account.server!r}")
    # MT5 account trade_mode 0 is DEMO. Refuse any non-demo account.
    if account.trade_mode != 0:
        raise RuntimeError("Safety stop: the logged-in MT5 account is not a demo account.")

    for symbol in SYMBOLS:
        info = mt5.symbol_info(symbol)
        if info is None or not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"XM symbol unavailable: {symbol}")

    session = requests.Session()
    headers = {"Authorization": f"Bearer {BRIDGE_TOKEN}"}
    print("Read-only XM demo market-data bridge running. No order functions are used.")
    last_candle_send = 0.0

    try:
        while True:
            quotes = []
            for symbol in SYMBOLS:
                tick = mt5.symbol_info_tick(symbol)
                if tick is None or tick.bid <= 0 or tick.ask <= 0:
                    continue
                quotes.append({
                    "symbol": symbol,
                    "bid": tick.bid,
                    "ask": tick.ask,
                    "time_utc": datetime.fromtimestamp(tick.time, timezone.utc).isoformat(),
                })

            if quotes:
                response = session.post(
                    f"{API_URL}/internal/mt5/quotes",
                    json={
                        "environment": "demo",
                        "broker_server": EXPECTED_SERVER,
                        "quotes": quotes,
                    },
                    headers=headers,
                    timeout=5,
                )
                response.raise_for_status()
                print(f"{datetime.now(timezone.utc).isoformat()} accepted: {response.json()}")
            else:
                print("No valid ticks received; feed remains disconnected.")

            if time.monotonic() - last_candle_send >= CANDLE_REFRESH_SECONDS:
                series = []
                for symbol in SYMBOLS:
                    for timeframe_name, timeframe_value in (("M15", mt5.TIMEFRAME_M15), ("H1", mt5.TIMEFRAME_H1)):
                        rates = mt5.copy_rates_from_pos(symbol, timeframe_value, 1, CANDLE_COUNT)
                        if rates is None or len(rates) < 50:
                            continue
                        candles = [{
                            "time_utc": datetime.fromtimestamp(int(bar["time"]), timezone.utc).isoformat(),
                            "open": float(bar["open"]),
                            "high": float(bar["high"]),
                            "low": float(bar["low"]),
                            "close": float(bar["close"]),
                        } for bar in rates]
                        series.append({"symbol": symbol, "timeframe": timeframe_name, "candles": candles})
                if series:
                    candle_response = session.post(
                        f"{API_URL}/internal/mt5/candles",
                        json={"environment": "demo", "broker_server": EXPECTED_SERVER, "series": series},
                        headers=headers,
                        timeout=10,
                    )
                    candle_response.raise_for_status()
                    print(f"Candle series accepted: {candle_response.json()}")
                else:
                    print("Insufficient MT5 candle history; strategy remains NO TRADE.")
                last_candle_send = time.monotonic()

            time.sleep(POLL_SECONDS)
    finally:
        session.close()
        mt5.shutdown()


if __name__ == "__main__":
    main()
