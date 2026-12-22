import asyncio
import logging
import os
import secrets
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.telegram_bot import start_telegram_tasks, stop_telegram_tasks, send_guardian_alert
from backend.strategy import fibonacci_trade_plan
from backend.supabase_storage import load_candles, save_candle_batch
from backend.execution_signals import attach_execution_freshness
from backend.biquote_market_data import fetch_biquote_chart

app = FastAPI(
    title="XM Trade Bot API",
    version="0.3.0",
    description="Demo-only read-only XM market data and strategy monitoring. No order execution.",
)

WEB_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("WEB_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=WEB_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["X-Web-Api-Token"],
)

QUOTE_MAX_AGE_SECONDS = 90
CANDLE_MAX_AGE_SECONDS = 172800
TIMEFRAME_MAX_AGE = {
    "M1": 180, "M3": 360, "M5": 600, "M15": 1800, "M30": 3600,
    "H1": 7200, "H2": 14400, "H4": 28800, "H8": 57600, "D1": 172800,
}
TIMEFRAME_MINUTES = {
    "M1": 1, "M3": 3, "M5": 5, "M15": 15, "M30": 30,
    "H1": 60, "H2": 120, "H4": 240, "H8": 480, "D1": 1440,
}
SYMBOLS = ["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash"]
SYMBOL_NAMES = {"GOLD":"Gold", "SILVER":"Silver", "BTCUSD":"Bitcoin / US Dollar", "ETHUSD":"Ethereum / US Dollar", "GER40Cash":"Germany 40 Cash", "US100Cash":"US 100 Cash", "US30Cash":"Wall Street 30 Cash"}
latest_quotes: dict[str, dict] = {}
latest_candles: dict[str, dict[str, list[dict]]] = {}


class MarketStatus(BaseModel):
    symbol: str
    display_name: str
    status: Literal["disconnected", "connected"]
    bid: float | None = None
    ask: float | None = None
    time_utc: datetime | None = None
    source: str


class QuoteUpdate(BaseModel):
    symbol: Literal["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash"]
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    time_utc: datetime


class QuoteBatch(BaseModel):
    environment: Literal["demo"]
    broker_server: str
    quotes: list[QuoteUpdate] = Field(min_length=1, max_length=7)


class Candle(BaseModel):
    time_utc: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)


class CandleSeries(BaseModel):
    symbol: Literal["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash"]
    timeframe: Literal["M1", "M3", "M5", "M15", "M30", "H1", "H2", "H4", "H8", "D1"]
    candles: list[Candle] = Field(min_length=50, max_length=300)


class CandleBatch(BaseModel):
    environment: Literal["demo"]
    broker_server: str
    series: list[CandleSeries] = Field(min_length=1, max_length=70)

class GuardianAlert(BaseModel):
    status: Literal["breached", "recovered"]
    equity: float = Field(gt=0, allow_inf_nan=False)
    floating_loss: float = Field(ge=0, allow_inf_nan=False)
    threshold: float = Field(gt=0, allow_inf_nan=False)
    remaining: float = Field(ge=0, allow_inf_nan=False)
    limit_percent: Literal[5.0] = 5.0


def authorize_bridge(authorization: str | None):
    expected = os.getenv("MT5_BRIDGE_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="MT5 bridge ingestion is not configured")
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")




def authorize_web_api(supplied: str | None):
    expected = os.getenv("WEB_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="Subscriber API access is not configured")
    if not supplied or not secrets.compare_digest(supplied.strip(), expected):
        raise HTTPException(status_code=401, detail="Unauthorized")

def authorize_execution_worker(supplied: str | None):
    expected = os.getenv("XM_EXECUTION_WORKER_TOKEN", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="Execution worker access is not configured")
    if not supplied or not secrets.compare_digest(supplied.strip(), expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


def ema(values: list[float], period: int) -> float:
    multiplier = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = (value * multiplier) + (result * (1 - multiplier))
    return result


candle_restore_status = {
    "status": "not_started",
    "requested_series": 0,
    "restored_series": 0,
    "restored_candles": 0,
    "completed_at": None,
    "error_type": None,
}


@app.on_event("startup")
async def start_background_services():
    requested_series = len(SYMBOLS) * len(TIMEFRAME_MAX_AGE)
    candle_restore_status.update(
        status="running",
        requested_series=requested_series,
        restored_series=0,
        restored_candles=0,
        completed_at=None,
        error_type=None,
    )
    logging.warning(
        "Candle restore starting: %s symbol/timeframe series requested.",
        requested_series,
    )

    try:
        restored = await asyncio.to_thread(
            load_candles, SYMBOLS, list(TIMEFRAME_MAX_AGE.keys())
        )

        if restored is None:
            candle_restore_status.update(
                status="failed",
                completed_at=datetime.now(timezone.utc).isoformat(),
                error_type="storage_restore_failed",
            )
            logging.error(
                "Candle restore failed; API is starting without restored history."
            )
        else:
            restored_series = 0
            restored_candles = 0
            for symbol, frames in restored.items():
                for timeframe, candles in frames.items():
                    if candles:
                        latest_candles.setdefault(symbol, {})[timeframe] = candles[-300:]
                        restored_series += 1
                        restored_candles += len(candles)

            candle_restore_status.update(
                status="completed",
                restored_series=restored_series,
                restored_candles=restored_candles,
                completed_at=datetime.now(timezone.utc).isoformat(),
            )
            logging.warning(
                "Candle restore completed: requested=%s, nonempty_series=%s, candles=%s.",
                requested_series,
                restored_series,
                restored_candles,
            )
    except Exception as exc:
        candle_restore_status.update(
            status="failed",
            completed_at=datetime.now(timezone.utc).isoformat(),
            error_type=type(exc).__name__,
        )
        logging.exception(
            "Unexpected candle restore error; API will continue without restored history."
        )

    start_telegram_tasks(app, snapshot_provider=telegram_snapshot)


@app.on_event("shutdown")
async def stop_background_services():
    await stop_telegram_tasks(app)


@app.get("/health")
def health():
    now = datetime.now(timezone.utc)
    return {
        "status": "ok",
        "service": "xm-trade-bot-api",
        "environment": "demo-only",
        "mt5_connected": any(
            0 <= (now - q["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS
            for q in latest_quotes.values()
        ),
        "order_execution_enabled": False,
        "candle_restore": dict(candle_restore_status),
        "time_utc": now,
    }


def _market_snapshot():
    now = datetime.now(timezone.utc)
    results = []
    for symbol in SYMBOLS:
        quote = latest_quotes.get(symbol)
        fresh = bool(
            quote
            and 0 <= (now - quote["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS
        )
        results.append(
            MarketStatus(
                symbol=symbol,
                display_name=SYMBOL_NAMES[symbol],
                status="connected" if fresh else "disconnected",
                bid=quote["bid"] if fresh else None,
                ask=quote["ask"] if fresh else None,
                time_utc=quote["time_utc"] if fresh else None,
                source="XM MT5 demo terminal (read-only)" if fresh else "XM MT5 bridge disconnected or quote stale",
            )
        )
    return results


def _signal_snapshot():
    now = datetime.now(timezone.utc)
    output = []
    for symbol in SYMBOLS:
        frames = latest_candles.get(symbol, {})
        for timeframe in ("M15", "M30", "H1", "H4", "D1"):
            mode = "SCALPING" if timeframe in ("M15", "M30") else "POSITIONAL"
            max_age = TIMEFRAME_MAX_AGE[timeframe]
            candles = frames.get(timeframe, [])
            item = {
                "symbol": symbol,
                "timeframe": timeframe,
                "mode": mode,
                "strategy_type": mode,
                "status": "NO_TRADE",
                "direction": None,
                "reason": "Waiting for sufficient fresh XM MT5 candles.",
                "trend": "UNKNOWN",
                "entry": None,
                "stop_loss": None,
                "take_profits": [],
                "risk_reward": [],
                "order_execution_enabled": False,
                "_candles": candles,
            }
            if len(candles) < 60:
                item["reason"] = "At least 60 completed candles are required for this timeframe."
                output.append(item)
                continue

            age = (now - candles[-1]["time_utc"]).total_seconds()
            if age < 0 or age > max_age:
                item["status"] = "DATA_UNAVAILABLE"
                item["reason"] = "XM MT5 candles are stale for this timeframe."
                output.append(item)
                continue

            closes = [c["close"] for c in candles]
            fast, slow = ema(closes, 20), ema(closes, 50)
            previous_fast = ema(closes[:-1], 20)
            trend = "BULLISH" if fast > slow else "BEARISH" if fast < slow else "NEUTRAL"
            item["trend"] = trend

            changes = [closes[i] - closes[i-1] for i in range(1, len(closes))]
            gains = [max(x, 0.0) for x in changes[-14:]]
            losses = [max(-x, 0.0) for x in changes[-14:]]
            avg_gain, avg_loss = sum(gains)/14, sum(losses)/14
            rsi = (
                100.0 if avg_loss == 0 and avg_gain > 0
                else 50.0 if avg_loss == 0
                else 100 - (100 / (1 + avg_gain/avg_loss))
            )
            item["rsi14"] = round(rsi, 2)

            cross_up = closes[-2] <= previous_fast and closes[-1] > fast
            cross_down = closes[-2] >= previous_fast and closes[-1] < fast
            direction = (
                "BUY" if trend == "BULLISH" and cross_up and 50 <= rsi <= 70
                else "SELL" if trend == "BEARISH" and cross_down and 30 <= rsi <= 50
                else None
            )

            if direction:
                fib = fibonacci_trade_plan(candles, direction)
                item["fibonacci"] = fib
                if fib.get("valid"):
                    item.update(
                        status="CONFIRMED_BUY_SETUP" if direction == "BUY" else "CONFIRMED_SELL_SETUP",
                        direction=direction,
                        entry=fib["entry"],
                        stop_loss=fib["stop_loss"],
                        take_profits=fib["take_profits"],
                        risk_reward=fib["risk_reward"],
                        reason="Timeframe EMA20/EMA50 trend, EMA20 pullback cross, RSI14 and Fibonacci confirmation.",
                    )
                else:
                    item.update(
                        status="WAIT",
                        reason="Directional confirmation found, but Fibonacci entry validation is not satisfied.",
                    )
            else:
                item["reason"] = "No complete trend, pullback and RSI confirmation on this timeframe."

            output.append(item)

    output = attach_execution_freshness(
        output,
        latest_quotes,
        now=now,
        timeframe_max_age=TIMEFRAME_MAX_AGE,
        quote_max_age_seconds=QUOTE_MAX_AGE_SECONDS,
    )
    return {
        "signals": output,
        "strategy": "Independent EMA20/EMA50 trend + EMA20 pullback cross + RSI14 + Fibonacci confirmation on each timeframe",
        "disclaimer": "Experimental demo monitoring only; informational plans are not validated trade instructions. No order is placed.",
        "order_execution_enabled": False,
    }


@app.get("/api/markets", response_model=list[MarketStatus])
def markets(x_web_api_token: str | None = Header(default=None)):
    authorize_web_api(x_web_api_token)
    return _market_snapshot()


@app.get("/api/signals")
def signals(x_web_api_token: str | None = Header(default=None)):
    authorize_web_api(x_web_api_token)
    return _signal_snapshot()


@app.get("/internal/execution/candidates")
def execution_candidates(x_execution_worker_token: str | None = Header(default=None)):
    """Read-only, authenticated feed of fresh confirmed setups for the future MT5 worker."""
    authorize_execution_worker(x_execution_worker_token)
    snapshot = _signal_snapshot()
    candidates = []
    for signal in snapshot["signals"]:
        if not signal.get("execution_candidate"):
            continue
        quote = latest_quotes.get(signal["symbol"])
        if not quote:
            continue
        candidates.append({
            "signal": signal,
            "quote": {
                "symbol": signal["symbol"],
                "bid": quote["bid"],
                "ask": quote["ask"],
                "time_utc": quote["time_utc"].isoformat(),
            },
            "broker_server": "XMGlobalMU-MT5 2",
            "environment": "demo",
        })
    return {
        "candidates": candidates,
        "candidate_count": len(candidates),
        "order_submission_enabled": False,
        "execution_worker_must_revalidate": True,
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }


def telegram_snapshot():
    """Internal read-only data provider; does not use website API authentication."""
    now = datetime.now(timezone.utc)
    mt5_connected = any(
        0 <= (now - q["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS
        for q in latest_quotes.values()
    )
    markets_data = _market_snapshot()
    markets_data = [
        item.model_dump() if hasattr(item, "model_dump") else item.dict()
        for item in markets_data
    ]
    return {
        "health": {"status": "ok", "mt5_connected": mt5_connected},
        "markets": markets_data,
        "signals": _signal_snapshot()["signals"],
    }


@app.get("/api/chart/{symbol}")
def chart_data(symbol: str, timeframe: str = "M15", x_web_api_token: str | None = Header(default=None)):
    authorize_web_api(x_web_api_token)
    if symbol not in SYMBOLS:
        raise HTTPException(status_code=404, detail="Unknown instrument")
    if timeframe not in TIMEFRAME_MAX_AGE:
        raise HTTPException(status_code=422, detail="Unsupported timeframe")
    now = datetime.now(timezone.utc)
    candles = latest_candles.get(symbol, {}).get(timeframe, [])
    quote = latest_quotes.get(symbol)
    quote_fresh = bool(quote and 0 <= (now - quote["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS)
    candle_fresh = bool(candles and 0 <= (now - candles[-1]["time_utc"]).total_seconds() <= TIMEFRAME_MAX_AGE[timeframe])
    if not candle_fresh or not quote_fresh:
        # Public reference-data fallback is chart-only. It is never copied into
        # latest_quotes/latest_candles, Supabase XM history, or the signal engine.
        external = fetch_biquote_chart(symbol, timeframe)
        if external and external.get("candle_fresh") and external.get("candles"):
            external_candles = external["candles"]
            completed = [c for c in external_candles if not c.get("is_open")]
            closes = [c["close"] for c in completed]
            external_trend = "UNKNOWN"
            external_fib = None
            if len(closes) >= 50:
                fast, slow = ema(closes, 20), ema(closes, 50)
                external_trend = "BULLISH" if fast > slow else "BEARISH" if fast < slow else "NEUTRAL"
                if external_trend in ("BULLISH", "BEARISH"):
                    raw_fib = fibonacci_trade_plan(completed, "BUY" if external_trend == "BULLISH" else "SELL")
                    external_fib = {
                        "direction": raw_fib.get("direction"),
                        "retracements": raw_fib.get("retracements", {}),
                    }

            daily = external.get("daily_candles") or []
            pivots = None
            if daily:
                prior_day = daily[-1]
                high, low, close = prior_day["high"], prior_day["low"], prior_day["close"]
                pp = (high + low + close) / 3
                pivots = {"PP": pp, "R1": 2*pp-low, "S1": 2*pp-high,
                          "R2": pp+(high-low), "S2": pp-(high-low),
                          "R3": high+2*(pp-low), "S3": low-2*(high-pp)}

            external_quote = external.get("quote")
            return {
                "symbol": symbol,
                "timeframe": timeframe,
                "status": "CONNECTED" if external.get("quote_fresh") else "PARTIAL_DATA",
                "trend": external_trend,
                "candles": external_candles,
                "quote": external_quote,
                "pivots": {k: round(v, 8) for k, v in pivots.items()} if pivots else None,
                "fibonacci": external_fib,
                "source": external["source"],
                "provider_symbol": external["provider_symbol"],
                "market_state": external.get("market_state"),
                "quote_age_seconds": external.get("quote_age_seconds"),
                "order_execution_enabled": False,
                "signals_enabled_for_source": False,
            }

        if not candle_fresh:
            return {"symbol": symbol, "timeframe": timeframe, "status": "DATA_UNAVAILABLE",
                    "reason": "XM MT5 data is stale and BiQuote reference data is unavailable or stale.",
                    "candles": [], "quote": None, "pivots": None, "fibonacci": None,
                    "source": "No fresh market-data source",
                    "order_execution_enabled": False}
    closes = [c["close"] for c in candles]
    trend = "UNKNOWN"
    fib = None
    if len(closes) >= 50:
        fast, slow = ema(closes, 20), ema(closes, 50)
        trend = "BULLISH" if fast > slow else "BEARISH" if fast < slow else "NEUTRAL"
        if trend in ("BULLISH", "BEARISH"):
            fib = fibonacci_trade_plan(candles, "BUY" if trend == "BULLISH" else "SELL")
    # Classic floor pivots use the previous completed daily candle,
    # regardless of the chart timeframe currently selected.
    daily_candles = latest_candles.get(symbol, {}).get("D1", [])
    daily_fresh = bool(
        daily_candles
        and 0 <= (now - daily_candles[-1]["time_utc"]).total_seconds() <= TIMEFRAME_MAX_AGE["D1"]
    )
    pivots = None
    if daily_fresh:
        daily = daily_candles[-1]
        high, low, close = daily["high"], daily["low"], daily["close"]
        pp = (high + low + close) / 3
        pivots = {"PP": pp, "R1": 2*pp-low, "S1": 2*pp-high,
                  "R2": pp+(high-low), "S2": pp-(high-low),
                  "R3": high+2*(pp-low), "S3": low-2*(high-pp)}
    return {"symbol": symbol, "timeframe": timeframe, "status": "CONNECTED" if quote_fresh else "PARTIAL_DATA",
            "trend": trend, "candles": candles,
            "quote": {"bid": quote["bid"], "ask": quote["ask"], "time_utc": quote["time_utc"]} if quote_fresh else None,
            "pivots": {k: round(v, 8) for k, v in pivots.items()} if pivots else None,
            "fibonacci": fib, "source": "XM MT5 demo feed (read-only)",
            "order_execution_enabled": False}


@app.post("/internal/mt5/quotes")
def receive_quotes(payload: QuoteBatch, authorization: str | None = Header(default=None)):
    authorize_bridge(authorization)
    if payload.broker_server != "XMGlobalMU-MT5 2":
        raise HTTPException(status_code=403, detail="Unexpected XM demo server")
    now = datetime.now(timezone.utc)
    accepted = 0
    for quote in payload.quotes:
        timestamp = quote.time_utc
        if timestamp.tzinfo is None:
            raise HTTPException(status_code=422, detail="Quote timestamps must include a timezone")
        age = (now - timestamp.astimezone(timezone.utc)).total_seconds()
        if age < -5 or age > QUOTE_MAX_AGE_SECONDS or quote.ask < quote.bid:
            continue
        latest_quotes[quote.symbol] = {
            "bid": quote.bid,
            "ask": quote.ask,
            "time_utc": timestamp.astimezone(timezone.utc),
        }
        accepted += 1
    return {"accepted": accepted, "order_execution_enabled": False, "time_utc": now}


@app.post("/internal/mt5/candles")
def receive_candles(payload: CandleBatch, authorization: str | None = Header(default=None)):
    authorize_bridge(authorization)
    if payload.broker_server != "XMGlobalMU-MT5 2":
        raise HTTPException(status_code=403, detail="Unexpected XM demo server")

    now = datetime.now(timezone.utc)
    accepted_items = []

    for series in payload.series:
        normalized = []
        for candle in series.candles:
            timestamp = candle.time_utc
            if timestamp.tzinfo is None:
                raise HTTPException(status_code=422, detail="Candle timestamps must include a timezone")

            timestamp = timestamp.astimezone(timezone.utc)
            age = (now - timestamp).total_seconds()

            if age < -60 or age > CANDLE_MAX_AGE_SECONDS:
                continue

            if candle.high < max(candle.open, candle.close, candle.low) or candle.low > min(candle.open, candle.close, candle.high):
                continue

            normalized.append({
                "time_utc": timestamp,
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
            })

        normalized.sort(key=lambda c: c["time_utc"])

        if len(normalized) >= 50:
            accepted_items.append({
                "symbol": series.symbol,
                "timeframe": series.timeframe,
                "candles": normalized[-300:],
            })

    if accepted_items and not save_candle_batch(accepted_items):
        raise HTTPException(
            status_code=503,
            detail="Candle persistence unavailable; batch was not accepted",
        )

    for item in accepted_items:
        latest_candles.setdefault(item["symbol"], {})[item["timeframe"]] = item["candles"]

    return {
        "accepted_series": len(accepted_items),
        "order_execution_enabled": False,
        "time_utc": now,
    }


@app.post("/internal/guardian-alert")
def receive_guardian_alert(payload: GuardianAlert, authorization: str | None = Header(default=None)):
    """Forward a validated Guardian state transition to the Telegram owner only."""
    authorize_bridge(authorization)

    expected_threshold = payload.equity * payload.limit_percent / 100.0
    if abs(payload.threshold - expected_threshold) > 0.02:
        raise HTTPException(status_code=422, detail="Guardian threshold does not match current equity and configured percentage")

    expected_breached = payload.floating_loss >= payload.threshold
    if (payload.status == "breached") != expected_breached:
        raise HTTPException(status_code=422, detail="Guardian status does not match aggregate floating loss")
    expected_remaining = max(0.0, payload.threshold - payload.floating_loss)
    if abs(payload.remaining - expected_remaining) > 0.02:
        raise HTTPException(status_code=422, detail="Guardian remaining allowance is inconsistent")

    try:
        send_guardian_alert(
            status=payload.status,
            equity=payload.equity,
            floating_loss=payload.floating_loss,
            threshold=payload.threshold,
            remaining=payload.remaining,
            limit_percent=payload.limit_percent,
        )
    except Exception as exc:
        logging.exception("Guardian Telegram alert delivery failed")
        raise HTTPException(status_code=502, detail="Guardian Telegram alert delivery failed") from exc

    return {"sent": True, "recipient": "owner", "order_execution_enabled": False}
