"""Demo-only execution risk controls. This module does not submit broker orders."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from typing import Any


@dataclass(frozen=True)
class RiskPolicy:
    risk_per_trade_pct: Decimal = Decimal("0.5")
    daily_loss_limit_pct: Decimal = Decimal("2.0")
    max_concurrent_positions: int = 2
    floating_loss_alert_pct: Decimal = Decimal("5.0")
    minimum_reward_risk: Decimal = Decimal("1.5")
    execution_enabled: bool = False
    live_execution_enabled: bool = False


DEFAULT_POLICY = RiskPolicy()


def _d(value: Any, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def calculate_volume(
    *,
    equity: Any,
    entry: Any,
    stop_loss: Any,
    tick_size: Any,
    tick_value_loss: Any,
    volume_min: Any,
    volume_max: Any,
    volume_step: Any,
    policy: RiskPolicy = DEFAULT_POLICY,
) -> dict[str, Any]:
    """Size a position from broker tick-loss specifications; round volume DOWN."""
    values = {
        "equity": _d(equity, "equity"),
        "entry": _d(entry, "entry"),
        "stop_loss": _d(stop_loss, "stop_loss"),
        "tick_size": _d(tick_size, "tick_size"),
        "tick_value_loss": _d(tick_value_loss, "tick_value_loss"),
        "volume_min": _d(volume_min, "volume_min"),
        "volume_max": _d(volume_max, "volume_max"),
        "volume_step": _d(volume_step, "volume_step"),
    }
    eq, entry_d, sl = values["equity"], values["entry"], values["stop_loss"]
    tick, tick_loss = values["tick_size"], values["tick_value_loss"]
    vmin, vmax, step = values["volume_min"], values["volume_max"], values["volume_step"]
    if eq <= 0 or entry_d <= 0 or sl <= 0 or tick <= 0 or tick_loss <= 0:
        raise ValueError("Equity, prices and broker tick specifications must be positive")
    if vmin <= 0 or vmax < vmin or step <= 0:
        raise ValueError("Invalid broker volume minimum, maximum or step")
    distance = abs(entry_d - sl)
    if distance <= 0:
        raise ValueError("A non-zero protective stop distance is required")

    risk_budget = eq * policy.risk_per_trade_pct / Decimal("100")
    loss_per_lot = (distance / tick) * tick_loss
    raw_volume = risk_budget / loss_per_lot
    # Broker volume steps are anchored at zero; never round risk upward.
    volume = (raw_volume / step).to_integral_value(rounding=ROUND_DOWN) * step
    if volume < vmin:
        raise ValueError("Minimum broker volume would exceed the configured risk budget")
    volume = min(volume, vmax)
    estimated_loss = loss_per_lot * volume
    if estimated_loss > risk_budget:
        raise ValueError("Calculated volume exceeds the configured risk budget")
    return {
        "volume": float(volume),
        "risk_budget": float(risk_budget),
        "estimated_stop_loss_amount": float(estimated_loss),
        "risk_percent_of_equity": float(estimated_loss / eq * Decimal("100")),
    }


def evaluate_entry_gate(
    *,
    account_mode: str,
    broker_server: str,
    data_source: str,
    quote_fresh: bool,
    candles_fresh: bool,
    closed_candle_signal: bool,
    stop_loss_present: bool,
    reward_risk: Any,
    daily_loss_amount: Any,
    day_start_equity: Any,
    open_position_count: int,
    retest_confirmed: bool = False,
    retest_zone_valid: bool = False,
    policy: RiskPolicy = DEFAULT_POLICY,
) -> dict[str, Any]:
    """Fail-closed policy check. It never enables execution by itself."""
    reasons: list[str] = []
    if account_mode.upper() != "DEMO":
        reasons.append("Account is not confirmed DEMO")
    if broker_server != "XMGlobalMU-MT5 2":
        reasons.append("Unexpected broker server")
    if data_source != "XM MT5":
        reasons.append("Only verified XM MT5 data may authorize entries")
    if not quote_fresh or not candles_fresh:
        reasons.append("Quote or completed candle data is stale")
    if not closed_candle_signal:
        reasons.append("No confirmed signal from a completed candle")
    if not retest_zone_valid:
        reasons.append("Price has not retested the strategy entry zone")
    if not retest_confirmed:
        reasons.append("Retest reaction is not confirmed; do not chase price")
    if not stop_loss_present:
        reasons.append("Protective stop-loss is required")
    rr = _d(reward_risk, "reward_risk")
    if rr < policy.minimum_reward_risk:
        reasons.append("Reward/risk is below the configured minimum")
    day_loss = _d(daily_loss_amount, "daily_loss_amount")
    day_equity = _d(day_start_equity, "day_start_equity")
    if day_equity <= 0 or day_loss < 0:
        reasons.append("Daily equity/loss inputs are invalid")
    elif day_loss >= day_equity * policy.daily_loss_limit_pct / Decimal("100"):
        reasons.append("Daily loss lockout reached")
    if open_position_count >= policy.max_concurrent_positions:
        reasons.append("Maximum concurrent positions reached")
    if not policy.execution_enabled:
        reasons.append("Demo execution switch is disabled")
    if policy.live_execution_enabled:
        reasons.append("Live execution must remain disabled")
    return {
        "approved": not reasons,
        "reasons": reasons,
        "execution_enabled": False,
        "live_execution_enabled": False,
    }


def floating_loss_guard(
    *, equity: Any, aggregate_floating_loss: Any,
    policy: RiskPolicy = DEFAULT_POLICY,
) -> dict[str, Any]:
    """Alert-only aggregate floating-loss guard; never closes/modifies positions."""
    eq = _d(equity, "equity")
    loss = _d(aggregate_floating_loss, "aggregate_floating_loss")
    if eq <= 0 or loss < 0:
        raise ValueError("Equity must be positive and floating loss non-negative")
    threshold = eq * policy.floating_loss_alert_pct / Decimal("100")
    return {
        "alert": loss >= threshold,
        "threshold_amount": float(threshold),
        "aggregate_floating_loss": float(loss),
        "auto_close_enabled": False,
        "position_modification_enabled": False,
    }
