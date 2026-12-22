"""Authenticated Windows MT5 executor poller — dry-run only.

It validates the local terminal identity and polls the API. It intentionally
contains no order_send call and cannot submit or modify broker orders.
"""
import os
import socket
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests

from backend.executor_auth import verify_executor_command

API_URL = os.getenv("XM_BOT_API_URL", "").rstrip("/")
TOKEN = os.getenv("MT5_EXECUTOR_TOKEN", "")
TERMINAL_PATH = os.getenv(
    "MT5_TERMINAL_PATH", r"C:\Program Files\MetaTrader 5\terminal64.exe"
)
SERVER = "XMGlobalMU-MT5 2"
WORKER_ID = os.getenv("MT5_EXECUTOR_WORKER_ID", socket.gethostname()[:100])
POLL_SECONDS = 5
DRY_RUN = os.getenv("EXECUTOR_DRY_RUN", "true").lower() == "true"


def main():
    if not API_URL or not TOKEN:
        raise SystemExit("Set XM_BOT_API_URL and MT5_EXECUTOR_TOKEN.")
    if not DRY_RUN:
        raise SystemExit("This build is dry-run only; EXECUTOR_DRY_RUN must remain true.")

    if not mt5.initialize(path=TERMINAL_PATH, timeout=60000):
        raise SystemExit(f"MT5 initialization failed: {mt5.last_error()}")

    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
    })

    try:
        while True:
            account = mt5.account_info()
            if (
                account is None
                or account.server != SERVER
                or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
            ):
                print("BLOCKED: expected XM demo account on", SERVER)
                time.sleep(POLL_SECONDS)
                continue

            try:
                response = session.post(
                    f"{API_URL}/internal/executor/claim",
                    json={"worker_id": WORKER_ID},
                    timeout=(5, 20),
                )
                response.raise_for_status()
                command = response.json().get("command")
                if not command:
                    time.sleep(POLL_SECONDS)
                    continue

                signature_valid = verify_executor_command(command, WORKER_ID)
                valid = (
                    signature_valid
                    and command.get("environment") == "demo"
                    and command.get("broker_server") == SERVER
                    and command.get("symbol") in {
                        "GOLD", "SILVER", "BTCUSD", "ETHUSD",
                        "GER40Cash", "US100Cash", "US30Cash"
                    }
                    and command.get("direction") in {"BUY", "SELL"}
                    and isinstance(command.get("payload"), dict)
                )
                status = "dry_run" if valid else "rejected"
                result = {
                    "mode": "dry_run",
                    "broker_verified": True,
                    "broker_server": account.server,
                    "account_login_suffix": str(account.login)[-4:],
                    "signature_valid": signature_valid,
                    "validated_payload_shape": valid,
                    "reason": "No order submission is implemented in this build.",
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                }
                ack = session.post(
                    f"{API_URL}/internal/executor/ack",
                    json={
                        "intent_id": command["intent_id"],
                        "worker_id": WORKER_ID,
                        "status": status,
                        "result": result,
                    },
                    timeout=(5, 20),
                )
                ack.raise_for_status()
                print("DRY-RUN ACK:", command["intent_id"], status)
            except requests.RequestException as exc:
                print("API communication failed:", type(exc).__name__)
                time.sleep(POLL_SECONDS)
            except (KeyError, TypeError, ValueError) as exc:
                print("Malformed intent; no order sent:", type(exc).__name__)
                time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("Stopping dry-run executor.")
    finally:
        session.close()
        mt5.shutdown()


if __name__ == "__main__":
    main()
