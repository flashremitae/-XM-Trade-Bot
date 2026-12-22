from datetime import datetime, timedelta, timezone

from backend.execution_signals import attach_execution_freshness


def test_freshness_requires_both_candles_and_quote():
    now = datetime.now(timezone.utc)
    signals = [{
        "symbol": "GOLD",
        "timeframe": "M15",
        "status": "CONFIRMED_BUY_SETUP",
        "direction": "BUY",
        "_candles": [{"time_utc": now - timedelta(minutes=5)}],
    }]
    quotes = {"GOLD": {
        "bid": 2000.0,
        "ask": 2000.5,
        "time_utc": now - timedelta(seconds=10),
    }}

    result = attach_execution_freshness(
        signals, quotes, now=now,
        timeframe_max_age={"M15": 1800},
        quote_max_age_seconds=90,
    )
    assert result[0]["data_fresh"] is True
    assert result[0]["quote_fresh"] is True
    assert result[0]["execution_candidate"] is True
    assert result[0]["candle_age_seconds"] == 300.0
    assert "_candles" not in result[0]


def test_stale_quote_blocks_execution_candidate_even_with_fresh_candles():
    now = datetime.now(timezone.utc)
    signals = [{
        "symbol": "GOLD",
        "timeframe": "M15",
        "status": "CONFIRMED_BUY_SETUP",
        "direction": "BUY",
        "_candles": [{"time_utc": now - timedelta(minutes=2)}],
    }]
    quotes = {"GOLD": {
        "bid": 2000.0,
        "ask": 2000.5,
        "time_utc": now - timedelta(minutes=3),
    }}

    result = attach_execution_freshness(
        signals, quotes, now=now,
        timeframe_max_age={"M15": 1800},
        quote_max_age_seconds=90,
    )
    assert result[0]["data_fresh"] is False
    assert result[0]["execution_candidate"] is False


def test_future_or_missing_timestamps_fail_closed():
    now = datetime.now(timezone.utc)
    signals = [{
        "symbol": "GOLD",
        "timeframe": "M15",
        "status": "CONFIRMED_BUY_SETUP",
        "direction": "BUY",
        "_candles": [{"time_utc": now + timedelta(seconds=5)}],
    }]
    result = attach_execution_freshness(
        signals, {}, now=now,
        timeframe_max_age={"M15": 1800},
        quote_max_age_seconds=90,
    )
    assert result[0]["data_fresh"] is False
    assert result[0]["execution_candidate"] is False
