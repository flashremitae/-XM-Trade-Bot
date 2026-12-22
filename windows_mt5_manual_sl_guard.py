"""
XM MT5 portfolio floating-loss guardian.

Read-only monitor: it never opens, closes, or modifies positions.
Defaults are fail-closed: guardian disabled.
"""
import os
import time

import MetaTrader5 as mt5
import requests

SERVER = "XMGlobalMU-MT5 2"
API_URL = os.getenv("XM_BOT_API_URL", "https://xm-trade-bot-api.onrender.com").rstrip("/")
BRIDGE_TOKEN = os.getenv("MT5_BRIDGE_TOKEN", "").strip()
_last_notification_warning = 0.0
_last_notification_attempt = 0.0
TERMINAL_PATH = os.getenv("MT5_TERMINAL_PATH", r"C:\Program Files\MetaTrader 5\terminal64.exe")
ENABLED = os.getenv("MANUAL_SL_GUARD_ENABLED", "false").strip().lower() == "true"
LOSS_LIMIT_PERCENT = float(os.getenv("MANUAL_SL_GUARD_LOSS_PERCENT", "5.0"))
POLL_SECONDS = max(1.0, float(os.getenv("MANUAL_SL_GUARD_POLL_SECONDS", "2")))


def aggregate_floating_loss(positions):
    """Sum losing position P/L only; winning positions never offset losses."""
    return sum(
        max(0.0, -(float(position.profit) + float(getattr(position, "swap", 0.0) or 0.0)))
        for position in positions
    )


def evaluate_loss_limit(equity, floating_loss, limit_percent=5.0):
    """Return (threshold_amount, breached) using current account equity."""
    equity = float(equity)
    limit_percent = float(limit_percent)
    if equity <= 0 or not 0 < limit_percent <= 100:
        raise ValueError("Equity must be positive and loss limit must be between 0 and 100.")
    threshold = equity * limit_percent / 100.0
    return threshold, float(floating_loss) >= threshold


def inspect_portfolio():
    account = mt5.account_info()
    if account is None or account.server != SERVER or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Safety lock: expected the XM demo account on XMGlobalMU-MT5 2.")

    positions = mt5.positions_get()
    if positions is None:
        print("ALERT: could not retrieve open positions; loss monitoring unavailable:", mt5.last_error())
        return None

    loss = aggregate_floating_loss(positions)
    threshold, breached = evaluate_loss_limit(account.equity, loss, LOSS_LIMIT_PERCENT)
    remaining = max(0.0, threshold - loss)
    status = "LIMIT REACHED" if breached else "within limit"
    print(
        f"Portfolio floating loss: {loss:.2f} / {threshold:.2f} "
        f"({LOSS_LIMIT_PERCENT:.2f}% of current equity {account.equity:.2f}); "
        f"remaining allowance={remaining:.2f}; {status}."
    )
    if breached:
        print(
            "WARNING: aggregate losing-position floating P/L has reached the configured limit. "
            "Alert only: no positions were closed or modified."
        )
    return {
        "breached": breached,
        "equity": float(account.equity),
        "floating_loss": float(loss),
        "threshold": float(threshold),
        "remaining": float(remaining),
    }


def send_guardian_notification(snapshot, status):
    """Send a state-change event through the authenticated backend to the Telegram owner."""
    global _last_notification_warning, _last_notification_attempt
    now = time.monotonic()
    if now - _last_notification_attempt < 30:
        return False
    _last_notification_attempt = now
    if not BRIDGE_TOKEN:
        if time.monotonic() - _last_notification_warning >= 30:
            print("Telegram alert unavailable: MT5_BRIDGE_TOKEN is not set in this Windows session.")
            _last_notification_warning = time.monotonic()
        return False

    payload = {
        "status": status,
        "equity": snapshot["equity"],
        "floating_loss": snapshot["floating_loss"],
        "threshold": snapshot["threshold"],
        "remaining": snapshot["remaining"],
        "limit_percent": LOSS_LIMIT_PERCENT,
    }
    try:
        response = requests.post(
            API_URL + "/internal/guardian-alert",
            headers={"Authorization": f"Bearer {BRIDGE_TOKEN}"},
            json=payload,
            timeout=(5, 15),
        )
        response.raise_for_status()
        print(f"Telegram owner {status} notification accepted by backend.")
        return True
    except Exception as exc:
        if time.monotonic() - _last_notification_warning >= 30:
            print(f"Telegram {status} notification failed; will retry: {type(exc).__name__}: {exc}")
            _last_notification_warning = time.monotonic()
        return False


def main():
    if not ENABLED:
        raise SystemExit(
            "Portfolio floating-loss guardian is DISABLED by default. "
            "Set MANUAL_SL_GUARD_ENABLED=true only after reviewing the read-only monitor."
        )
    if not 0 < LOSS_LIMIT_PERCENT <= 100:
        raise SystemExit("MANUAL_SL_GUARD_LOSS_PERCENT must be >0 and <=100.")
    if not mt5.initialize(path=TERMINAL_PATH, timeout=60000):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
    try:
        account = mt5.account_info()
        if account is None or account.server != SERVER or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit("Safety lock: not connected to the expected XM demo account.")
        print(
            f"Read-only portfolio loss guardian connected: {account.server}; "
            f"equity={account.equity:.2f}; limit={LOSS_LIMIT_PERCENT:.2f}%; "
            "all positions included; no trade/position modification functions are used."
        )
        last_breached = None
        while True:
            try:
                snapshot = inspect_portfolio()
                if snapshot is not None:
                    breached = snapshot["breached"]
                    notification_status = None
                    if breached and last_breached is not True:
                        notification_status = "breached"
                        print("ALERT STATE: loss limit crossed.")
                    elif not breached and last_breached is True:
                        notification_status = "recovered"
                        print("RECOVERY: aggregate floating loss is back below the limit.")

                    if notification_status is None:
                        last_breached = breached
                    elif send_guardian_notification(snapshot, notification_status):
                        last_breached = breached
            except Exception as exc:
                print(f"Guardian cycle failed closed: {type(exc).__name__}: {exc}")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("Stopping portfolio floating-loss guardian.")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
