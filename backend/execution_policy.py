"""Fail-closed risk policy for the future MT5 demo execution worker.

This module deliberately does not connect to MetaTrader5 or place orders.
It validates a proposed demo order and calculates a conservative volume.
The Windows MT5 worker must call this policy before any order_send call.
"""
from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Any


EXPECTED_DEMO_SERVER = "XMGlobalMU-MT5 2"
MAX_RISK_FRACTION = 0.005
MAX_DAILY_LOSS_FRACTION = 0.02
MAX_CONCURRENT_POSITIONS = 2


class ExecutionRejected(ValueError):
    """Raised when an order fails a mandatory execution safety check."""


@dataclass(frozen=True)
class InstrumentSpec:
    tick_size: float
    tick_value: float
    volume_min: float
    volume_max: float
    volume_step: float


@dataclass(frozen=True)
class OrderPlan:
    symbol: str
    direction: str
    volume: float
    entry: float
    stop_loss: float
    take_profit: float
    risk_amount: float
    reward_amount: float


def execution_enabled(env: dict[str, str] | None = None) -> bool:
    """Execution is OFF unless explicitly enabled and explicitly demo-only."""
    values = os.environ if env is None else env
    return (
        values.get("XM_EXECUTION_ENABLED", "").strip().lower() == "true"
        and values.get("XM_EXECUTION_ENVIRONMENT", "").strip().lower() == "demo"
    )


def assert_demo_account(account: dict[str, Any]) -> None:
    """Reject real, contest, unknown, or wrong-server accounts."""
    server = str(account.get("server", "")).strip()
    trade_mode = account.get("trade_mode")
    # MetaTrader5 ACCOUNT_TRADE_MODE_DEMO is 0. Require an explicit value.
    if server != EXPECTED_DEMO_SERVER:
        raise ExecutionRejected("Connected account is not the approved XM demo server")
    if trade_mode != 0:
        raise ExecutionRejected("Account trade mode is not explicitly DEMO")
    if account.get("login") in (None, "", 0):
        raise ExecutionRejected("MT5 account identity is unavailable")


def validate_signal(signal: dict[str, Any], *, quote: dict[str, float]) -> None:
    """Require a confirmed, fresh, directional plan with protective prices."""
    now = datetime.now(timezone.utc)

    def timestamp_age(value: Any, label: str) -> float:
        if not isinstance(value, str) or not value:
            raise ExecutionRejected(f"{label} timestamp is missing")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ExecutionRejected(f"{label} timestamp is invalid") from exc
        if parsed.tzinfo is None:
            raise ExecutionRejected(f"{label} timestamp must include a timezone")
        age = (now - parsed.astimezone(timezone.utc)).total_seconds()
        if age < 0:
            raise ExecutionRejected(f"{label} timestamp is in the future")
        return age

    if signal.get("status") not in ("CONFIRMED_BUY_SETUP", "CONFIRMED_SELL_SETUP"):
        raise ExecutionRejected("Signal is not a confirmed setup")
    direction = signal.get("direction")
    if direction not in ("BUY", "SELL"):
        raise ExecutionRejected("Signal direction is invalid")
    if signal.get("data_fresh") is not True or signal.get("quote_fresh") is not True:
        raise ExecutionRejected("Market data and quote are not explicitly verified as fresh")
    candle_age = timestamp_age(signal.get("candle_time_utc"), "Candle")
    quote_age = timestamp_age(signal.get("quote_time_utc"), "Quote")
    candle_limit = signal.get("max_candle_age_seconds")
    quote_limit = signal.get("quote_max_age_seconds")
    if not isinstance(candle_limit, (int, float)) or candle_limit <= 0 or candle_age > candle_limit:
        raise ExecutionRejected("Candle data is stale")
    if not isinstance(quote_limit, (int, float)) or quote_limit <= 0 or quote_age > quote_limit:
        raise ExecutionRejected("Quote data is stale")
    quote_timestamp = quote.get("time_utc")
    if not isinstance(quote_timestamp, str) or quote_timestamp != signal.get("quote_time_utc"):
        raise ExecutionRejected("Quote timestamp does not match the verified signal snapshot")
    if signal.get("symbol") != quote.get("symbol"):
        raise ExecutionRejected("Signal and quote symbols do not match")
    bid, ask = quote.get("bid"), quote.get("ask")
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in (bid, ask)):
        raise ExecutionRejected("A valid live bid and ask are required")
    if ask < bid:
        raise ExecutionRejected("Quote ask is below bid")
    entry = signal.get("entry")
    sl = signal.get("stop_loss")
    targets = signal.get("take_profits")
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in (entry, sl)):
        raise ExecutionRejected("A valid entry and stop loss are mandatory")
    if not isinstance(targets, list) or not targets:
        raise ExecutionRejected("At least one take-profit target is mandatory")
    tp = targets[0]
    if not isinstance(tp, (int, float)) or not math.isfinite(tp) or tp <= 0:
        raise ExecutionRejected("First take-profit target is invalid")
    market_entry = ask if direction == "BUY" else bid
    if direction == "BUY" and not (sl < market_entry < tp):
        raise ExecutionRejected("BUY requires SL below and TP above the executable market price")
    if direction == "SELL" and not (tp < market_entry < sl):
        raise ExecutionRejected("SELL requires TP below and SL above the executable market price")


def build_order_plan(
    signal: dict[str, Any],
    *,
    quote: dict[str, float],
    equity: float,
    daily_loss: float,
    open_positions: int,
    spec: InstrumentSpec,
) -> OrderPlan:
    """Validate and size one order using <=0.5% equity risk."""
    validate_signal(signal, quote=quote)
    if not math.isfinite(equity) or equity <= 0:
        raise ExecutionRejected("Account equity is invalid")
    if not math.isfinite(daily_loss) or daily_loss < 0:
        raise ExecutionRejected("Daily loss value is invalid")
    if daily_loss >= equity * MAX_DAILY_LOSS_FRACTION:
        raise ExecutionRejected("Daily loss lockout reached")
    if open_positions >= MAX_CONCURRENT_POSITIONS:
        raise ExecutionRejected("Maximum concurrent position count reached")
    if open_positions < 0:
        raise ExecutionRejected("Open position count is invalid")
    for value in (spec.tick_size, spec.tick_value, spec.volume_min, spec.volume_max, spec.volume_step):
        if not math.isfinite(value) or value <= 0:
            raise ExecutionRejected("Broker instrument specification is invalid")
    if spec.volume_max < spec.volume_min or spec.volume_step > spec.volume_max:
        raise ExecutionRejected("Broker volume limits are inconsistent")

    direction = signal["direction"]
    entry = float(quote["ask"] if direction == "BUY" else quote["bid"])
    sl = float(signal["stop_loss"])
    tp = float(signal["take_profits"][0])
    stop_distance = abs(entry - sl)
    if stop_distance <= 0:
        raise ExecutionRejected("Stop-loss distance must be positive")

    risk_per_lot = (stop_distance / spec.tick_size) * spec.tick_value
    if not math.isfinite(risk_per_lot) or risk_per_lot <= 0:
        raise ExecutionRejected("Unable to calculate monetary risk from broker tick values")
    risk_budget = equity * MAX_RISK_FRACTION
    raw_volume = risk_budget / risk_per_lot
    stepped_volume = math.floor((raw_volume + 1e-12) / spec.volume_step) * spec.volume_step
    volume = min(stepped_volume, spec.volume_max)
    if volume < spec.volume_min:
        raise ExecutionRejected("Minimum broker volume would exceed the 0.5% risk budget")

    # Round down to the broker's volume precision without increasing risk.
    precision = max(0, min(8, len(str(spec.volume_step).split(".")[-1].rstrip("0"))))
    volume = round(volume, precision)
    risk_amount = risk_per_lot * volume
    if risk_amount > risk_budget + 1e-8:
        raise ExecutionRejected("Calculated order exceeds the 0.5% equity risk budget")

    reward_distance = abs(tp - entry)
    reward_amount = (reward_distance / spec.tick_size) * spec.tick_value * volume
    if reward_amount <= 0:
        raise ExecutionRejected("Take-profit reward calculation is invalid")

    return OrderPlan(
        symbol=str(signal["symbol"]),
        direction=direction,
        volume=volume,
        entry=entry,
        stop_loss=sl,
        take_profit=tp,
        risk_amount=round(risk_amount, 8),
        reward_amount=round(reward_amount, 8),
    )
