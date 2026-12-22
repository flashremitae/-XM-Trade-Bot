"""XM Windows MT5 execution-worker scaffold (strict dry-run only).

This worker connects to the approved XM DEMO terminal, polls the authenticated
read-only candidate feed, and independently revalidates candidates. It NEVER
submits, modifies, or closes orders. A later separately reviewed change is
required before any order API can be introduced.
"""
from __future__ import annotations

import logging
import math
import os
import time
from datetime import datetime, timezone
from typing import Any

import requests

from backend.execution_policy import (
    EXPECTED_DEMO_SERVER,
    ExecutionRejected,
    validate_signal,
)

LOG = logging.getLogger("xm_demo_execution_worker")
SERVER = EXPECTED_DEMO_SERVER
DEFAULT_API_URL = "https://xm-trade-bot-api.onrender.com"
POLL_SECONDS = max(2.0, float(os.getenv("XM_EXECUTION_POLL_SECONDS", "5")))
LOCAL_TICK_MAX_AGE_SECONDS = 15


def verify_demo_account(account: Any, demo_trade_mode: int = 0) -> None:
    """Fail closed unless this is the exact approved demo account."""
    if account is None:
        raise ExecutionRejected("MT5 account information unavailable")
    if str(getattr(account, "server", "")).strip() != SERVER:
        raise ExecutionRejected("Wrong MT5 server; expected approved XM demo server")
    if getattr(account, "trade_mode", None) != demo_trade_mode:
        raise ExecutionRejected("MT5 account is not explicitly DEMO")
    if not getattr(account, "login", None):
        raise ExecutionRejected("MT5 account login unavailable")
    if getattr(account, "trade_allowed", None) is not True:
        raise ExecutionRejected("MT5 terminal/account does not permit trading")
    if getattr(account, "trade_expert", None) is not True:
        raise ExecutionRejected("MT5 expert trading is not enabled")


def validate_local_tick(tick: Any, *, now_epoch: float | None = None) -> dict[str, float]:
    """Validate a recent local terminal tick; return normalized prices."""
    if tick is None:
        raise ExecutionRejected("Local MT5 tick unavailable")
    current = time.time() if now_epoch is None else float(now_epoch)
    stamp = getattr(tick, "time", None)
    bid = getattr(tick, "bid", None)
    ask = getattr(tick, "ask", None)
    if not isinstance(stamp, (int, float)) or stamp <= 0:
        raise ExecutionRejected("Local MT5 tick timestamp unavailable")
    age = current - float(stamp)
    if age < 0 or age > LOCAL_TICK_MAX_AGE_SECONDS:
        raise ExecutionRejected("Local MT5 tick is stale or from the future")
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in (bid, ask)):
        raise ExecutionRejected("Local MT5 bid/ask is invalid")
    if ask < bid:
        raise ExecutionRejected("Local MT5 ask is below bid")
    return {"bid": float(bid), "ask": float(ask), "age_seconds": age}


def validate_candidate(candidate: dict[str, Any], *, tick: Any, now_epoch: float | None = None) -> dict[str, Any]:
    """Validate server candidate and independent local quote; no trading action."""
    signal = candidate.get("signal")
    quote = candidate.get("quote")
    if not isinstance(signal, dict) or not isinstance(quote, dict):
        raise ExecutionRejected("Candidate signal/quote payload is malformed")
    validate_signal(signal, quote=quote)
    if candidate.get("broker_server") != SERVER or candidate.get("environment") != "demo":
        raise ExecutionRejected("Candidate is not explicitly from the approved XM demo environment")
    if quote.get("symbol") != signal.get("symbol"):
        raise ExecutionRejected("Candidate quote symbol does not match signal")
    local = validate_local_tick(tick, now_epoch=now_epoch)
    direction = signal.get("direction")
    sl, targets = signal.get("stop_loss"), signal.get("take_profits")
    if not isinstance(sl, (int, float)) or not isinstance(targets, list) or not targets:
        raise ExecutionRejected("Candidate has no mandatory SL/TP")
    tp = targets[0]
    market = local["ask"] if direction == "BUY" else local["bid"]
    if direction == "BUY" and not (sl < market < tp):
        raise ExecutionRejected("BUY SL/TP no longer bracket local market price")
    if direction == "SELL" and not (tp < market < sl):
        raise ExecutionRejected("SELL SL/TP no longer bracket local market price")
    return {
        "symbol": signal["symbol"],
        "direction": direction,
        "local_bid": local["bid"],
        "local_ask": local["ask"],
        "local_tick_age_seconds": round(local["age_seconds"], 3),
        "stop_loss": float(sl),
        "take_profit": float(tp),
        "result": "VALIDATED_DRY_RUN_ONLY",
        "order_sent": False,
    }


def main() -> None:
    api_url = os.getenv("XM_BOT_API_URL", DEFAULT_API_URL).rstrip("/")
    worker_token = os.getenv("XM_EXECUTION_WORKER_TOKEN", "").strip()
    terminal_path = os.getenv(
        "MT5_TERMINAL_PATH",
        r"C:\\Program Files\\MetaTrader 5\\terminal64.exe",
    )
    if not worker_token:
        raise SystemExit("Set XM_EXECUTION_WORKER_TOKEN in the Windows environment.")
    if os.getenv("XM_EXECUTION_DRY_RUN", "true").strip().lower() != "true":
        raise SystemExit("This worker is dry-run only. XM_EXECUTION_DRY_RUN must remain true.")
    if os.getenv("XM_EXECUTION_ENABLED", "false").strip().lower() == "true":
        raise SystemExit("Execution flag must remain disabled for the dry-run worker.")

    try:
        import MetaTrader5 as mt5
    except ImportError as exc:
        raise SystemExit("Install the MetaTrader5 Python package in the Windows Python 3.12 environment.") from exc

    if not mt5.initialize(path=terminal_path, timeout=60000):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")

    session = requests.Session()
    session.headers.update({"X-Execution-Worker-Token": worker_token})
    seen: set[tuple[str, str, str]] = set()
    try:
        account = mt5.account_info()
        verify_demo_account(account, mt5.ACCOUNT_TRADE_MODE_DEMO)
        LOG.warning(
            "Connected to approved demo account server=%s login=%s. DRY RUN ONLY; no orders can be sent.",
            account.server, account.login,
        )
        while True:
            try:
                # Re-check account identity every polling cycle; stop on any change.
                account = mt5.account_info()
                verify_demo_account(account, mt5.ACCOUNT_TRADE_MODE_DEMO)
                response = session.get(
                    api_url + "/internal/execution/candidates",
                    timeout=(5, 20),
                )
                response.raise_for_status()
                payload = response.json()
                if payload.get("order_submission_enabled") is not False:
                    raise ExecutionRejected("Backend candidate feed did not explicitly disable order submission")
                for candidate in payload.get("candidates", []):
                    signal = candidate.get("signal") or {}
                    key = (
                        str(signal.get("symbol", "")),
                        str(signal.get("timeframe", "")),
                        str(signal.get("candle_time_utc", "")),
                    )
                    if key in seen:
                        continue
                    symbol = str(signal.get("symbol", ""))
                    if not symbol or not mt5.symbol_select(symbol, True):
                        raise ExecutionRejected(f"MT5 symbol unavailable: {symbol or 'missing'}")
                    tick = mt5.symbol_info_tick(symbol)
                    result = validate_candidate(candidate, tick=tick)
                    LOG.warning("DRY RUN CANDIDATE: %s", result)
                    seen.add(key)
                if len(seen) > 2000:
                    seen.clear()
            except (requests.RequestException, ValueError, ExecutionRejected) as exc:
                LOG.error("Worker cycle failed closed: %s", exc)
            except Exception:
                LOG.exception("Unexpected worker error; no order action is available.")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        LOG.warning("Stopping XM demo execution worker.")
    finally:
        session.close()
        mt5.shutdown()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    main()
