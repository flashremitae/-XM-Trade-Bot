from types import SimpleNamespace

import pytest

from backend.execution_policy import ExecutionRejected
from windows_mt5_execution_worker import validate_candidate, validate_local_tick, verify_demo_account


def test_worker_accepts_only_expected_demo_account():
    verify_demo_account(SimpleNamespace(
        server="XMGlobalMU-MT5 2", trade_mode=0, login=123,
        trade_allowed=True, trade_expert=True,
    ))
    with pytest.raises(ExecutionRejected):
        verify_demo_account(SimpleNamespace(
            server="Other", trade_mode=0, login=123,
            trade_allowed=True, trade_expert=True,
        ))


def test_worker_rejects_missing_trading_permissions():
    with pytest.raises(ExecutionRejected):
        verify_demo_account(SimpleNamespace(
            server="XMGlobalMU-MT5 2", trade_mode=0, login=123,
            trade_allowed=True, trade_expert=False,
        ))


def test_local_tick_must_be_recent_and_valid():
    tick = SimpleNamespace(time=1000, bid=2000.0, ask=2000.5)
    assert validate_local_tick(tick, now_epoch=1005)["age_seconds"] == 5
    with pytest.raises(ExecutionRejected):
        validate_local_tick(tick, now_epoch=1020)
    with pytest.raises(ExecutionRejected):
        validate_local_tick(SimpleNamespace(time=1000, bid=0, ask=1), now_epoch=1001)


def test_candidate_is_validated_against_local_price_and_never_submits():
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).isoformat()
    candidate = {
        "broker_server": "XMGlobalMU-MT5 2",
        "environment": "demo",
        "signal": {
            "symbol": "GOLD", "timeframe": "M15",
            "status": "CONFIRMED_BUY_SETUP", "direction": "BUY",
            "data_fresh": True, "quote_fresh": True,
            "candle_time_utc": stamp, "quote_time_utc": stamp,
            "max_candle_age_seconds": 1800, "quote_max_age_seconds": 90,
            "entry": 2000.0, "stop_loss": 1990.0, "take_profits": [2020.0],
        },
        "quote": {"symbol": "GOLD", "bid": 2000.0, "ask": 2000.5, "time_utc": stamp},
    }
    result = validate_candidate(
        candidate,
        tick=SimpleNamespace(time=1000, bid=2000.0, ask=2000.5),
        now_epoch=1001,
    )
    assert result["result"] == "VALIDATED_DRY_RUN_ONLY"
    assert result["order_sent"] is False


def test_candidate_rejected_if_local_price_invalidates_sl_tp():
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).isoformat()
    candidate = {
        "broker_server": "XMGlobalMU-MT5 2", "environment": "demo",
        "signal": {
            "symbol": "GOLD", "timeframe": "M15",
            "status": "CONFIRMED_BUY_SETUP", "direction": "BUY",
            "data_fresh": True, "quote_fresh": True,
            "candle_time_utc": stamp, "quote_time_utc": stamp,
            "max_candle_age_seconds": 1800, "quote_max_age_seconds": 90,
            "entry": 2000.0, "stop_loss": 1990.0, "take_profits": [2020.0],
        },
        "quote": {"symbol": "GOLD", "bid": 2000.0, "ask": 2000.5, "time_utc": stamp},
    }
    with pytest.raises(ExecutionRejected):
        validate_candidate(
            candidate,
            tick=SimpleNamespace(time=1000, bid=2021.0, ask=2021.5),
            now_epoch=1001,
        )
