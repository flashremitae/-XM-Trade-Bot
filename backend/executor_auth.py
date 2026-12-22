"""Short-lived HMAC command envelopes for the Windows executor."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta, timezone


def _canonical(body: dict) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sign_executor_command(intent: dict, worker_id: str, ttl_seconds: int = 25) -> dict:
    secret = os.getenv("MT5_EXECUTOR_SIGNING_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("MT5 executor signing secret must be at least 32 characters")
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat()
    body = {
        "intent_id": str(intent["id"]),
        "worker_id": worker_id,
        "environment": intent["environment"],
        "broker_server": intent["broker_server"],
        "symbol": intent["symbol"],
        "direction": intent["direction"],
        "payload": intent["payload"],
        "expires_at": expires_at,
    }
    signature = hmac.new(secret.encode("utf-8"), _canonical(body), hashlib.sha256).hexdigest()
    return {**body, "signature": signature}


def verify_executor_command(command: dict, worker_id: str) -> bool:
    secret = os.getenv("MT5_EXECUTOR_SIGNING_SECRET", "")
    if len(secret) < 32 or not isinstance(command, dict):
        return False
    signature = command.get("signature")
    if not isinstance(signature, str):
        return False
    body = {key: value for key, value in command.items() if key != "signature"}
    expected = hmac.new(secret.encode("utf-8"), _canonical(body), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    if body.get("worker_id") != worker_id:
        return False
    try:
        expiry = datetime.fromisoformat(body["expires_at"])
    except (KeyError, TypeError, ValueError):
        return False
    if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
        return False
    return True
