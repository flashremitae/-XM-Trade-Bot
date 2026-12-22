from datetime import datetime, timezone

import pytest

from backend.execution_policy import (
    ExecutionRejected,
    InstrumentSpec,
    assert_demo_account,
    build_order_plan,
    execution_enabled,
)


SNAPSHOT_TIME = datetime.now(timezone.utc).isoformat()


def valid_signal(direction="BUY"):
    now = SNAPSHOT_TIME
    if direction == "BUY":
        return {
            "symbol": "GOLD",
            "status": "CONFIRMED_BUY_SETUP",
            "direction": "BUY",
            "data_fresh": True,
            "quote_fresh": True,
            "candle_time_utc": now,
            "quote_time_utc": now,
            "max_candle_age_seconds": 1800,
            "quote_max_age_seconds": 90,
            "entry": 2000.0,
            "stop_loss": 1990.0,
            "take_profits": [2020.0],
        }
    return {
        "symbol": "GOLD",
        "status": "CONFIRMED_SELL_SETUP",
        "direction": "SELL",
        "data_fresh": True,
        "quote_fresh": True,
        "candle_time_utc": now,
        "quote_time_utc": now,
        "max_candle_age_seconds": 1800,
        "quote_max_age_seconds": 90,
        "entry": 2000.0,
        "stop_loss": 2010.0,
        "take_profits": [1980.0],
    }


QUOTE = {"symbol": "GOLD", "bid": 1999.0, "ask": 2000.0, "time_utc": SNAPSHOT_TIME}
SPEC = InstrumentSpec(
    tick_size=0.01,
    tick_value=1.0,
    volume_min=0.01,
    volume_max=100.0,
    volume_step=0.01,
)


def test_execution_is_disabled_unless_both_explicit_demo_flags_are_set():
    assert execution_enabled({}) is False
    assert execution_enabled({"XM_EXECUTION_ENABLED": "true"}) is False
    assert execution_enabled({
        "XM_EXECUTION_ENABLED": "true",
        "XM_EXECUTION_ENVIRONMENT": "real",
    }) is False
    assert execution_enabled({
        "XM_EXECUTION_ENABLED": "true",
        "XM_EXECUTION_ENVIRONMENT": "demo",
    }) is True


def test_only_expected_demo_server_and_trade_mode_are_accepted():
    assert_demo_account({
        "server": "XMGlobalMU-MT5 2",
        "trade_mode": 0,
        "login": 123456,
    })
    with pytest.raises(ExecutionRejected):
        assert_demo_account({
            "server": "XMGlobalMU-MT5 2",
            "trade_mode": 2,
            "login": 123456,
        })
    with pytest.raises(ExecutionRejected):
        assert_demo_account({
            "server": "Other server",
            "trade_mode": 0,
            "login": 123456,
        })


def test_builds_buy_plan_with_risk_at_or_below_half_percent():
    plan = build_order_plan(
        valid_signal(), quote=QUOTE, equity=5000.0, daily_loss=0.0,
        open_positions=0, spec=SPEC,
    )
    assert plan.direction == "BUY"
    assert plan.stop_loss == 1990.0
    assert plan.take_profit == 2020.0
    assert plan.risk_amount <= 25.0
    assert plan.volume >= SPEC.volume_min


def test_rejects_stale_or_unconfirmed_signal():
    signal = valid_signal()
    signal["data_fresh"] = False
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            signal, quote=QUOTE, equity=5000.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )
    signal = valid_signal()
    signal["status"] = "WAIT"
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            signal, quote=QUOTE, equity=5000.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )


def test_rejects_daily_loss_lockout_and_position_limit():
    for daily_loss, positions in ((100.0, 0), (0.0, 2)):
        with pytest.raises(ExecutionRejected):
            build_order_plan(
                valid_signal(), quote=QUOTE, equity=5000.0,
                daily_loss=daily_loss, open_positions=positions, spec=SPEC,
            )


def test_rejects_missing_stop_or_target_and_wrong_direction_prices():
    signal = valid_signal()
    signal["stop_loss"] = None
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            signal, quote=QUOTE, equity=5000.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )
    signal = valid_signal()
    signal["take_profits"] = []
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            signal, quote=QUOTE, equity=5000.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )
    signal = valid_signal()
    signal["stop_loss"] = 2005.0
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            signal, quote=QUOTE, equity=5000.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )


def test_rejects_volume_below_broker_minimum_instead_of_rounding_up():
    with pytest.raises(ExecutionRejected):
        build_order_plan(
            valid_signal(), quote=QUOTE, equity=1.0, daily_loss=0.0,
            open_positions=0, spec=SPEC,
        )
