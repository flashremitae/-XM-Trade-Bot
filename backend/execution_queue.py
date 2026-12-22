"""Server-side access to the durable demo execution-intent queue.

This module never talks to the broker and never submits orders.
"""
from __future__ import annotations

import logging
import os

import requests

logger = logging.getLogger(__name__)


def _config() -> tuple[str, str] | None:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        return None
    return url, key


def _rpc(name: str, payload: dict):
    config = _config()
    if not config:
        raise RuntimeError("Execution queue storage is not configured")
    url, key = config
    response = requests.post(
        f"{url}/rest/v1/rpc/{name}",
        headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=(5, 15),
    )
    response.raise_for_status()
    return response.json()


def claim_execution_intent(worker_id: str, lease_seconds: int = 30):
    return _rpc(
        "claim_execution_intent",
        {"p_worker_id": worker_id, "p_lease_seconds": lease_seconds},
    )


def acknowledge_execution_intent(
    intent_id: str, worker_id: str, status: str, result: dict
):
    if status not in {"dry_run", "rejected", "unknown"}:
        raise ValueError("Unsupported acknowledgement status")
    return _rpc(
        "ack_execution_intent",
        {
            "p_intent_id": intent_id,
            "p_worker_id": worker_id,
            "p_status": status,
            "p_result": result,
        },
    )
