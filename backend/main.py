import asyncio
import logging
import math
import os
import secrets
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.telegram_bot import start_telegram_tasks, stop_telegram_tasks
from backend.strategy import fibonacci_trade_plan
from backend.supabase_storage import load_candles, save_candle_batch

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
TIMEFRAME_MAX_AGE = {"M1": 180, "M3": 360, "M5": 600, "M15": 1800, "M30": 3600, "H1": 7200, "H2": 14400, "H4": 28800, "H8": 57600, "D1": 172800}
TIMEFRAME_MINUTES = {"M1": 1, "M3": 3, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H2": 120, "H4": 240, "H8": 480, "D1": 1440}
SYMBOLS = ["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash", "US500Cash", "NETH25Cash", "OILCash"]
SYMBOL_NAMES = {"GOLD":"Gold", "SILVER":"Silver", "BTCUSD":"Bitcoin / US Dollar", "ETHUSD":"Ethereum / US Dollar", "GER40Cash":"Germany 40 Cash", "US100Cash":"US 100 Cash", "US30Cash":"Wall Street 30 Cash", "US500Cash":"US 500 Cash", "NETH25Cash":"Netherlands 25 Cash", "OILCash":"WTI Oil Cash"}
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
    symbol: Literal["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash", "US500Cash", "NETH25Cash", "OILCash"]
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    time_utc: datetime


class QuoteBatch(BaseModel):
    environment: Literal["demo"]
    broker_server: str
    quotes: list[QuoteUpdate] = Field(min_length=1, max_length=10)


class Candle(BaseModel):
    time_utc: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)


class CandleSeries(BaseModel):
    symbol: Literal["GOLD", "SILVER", "BTCUSD", "ETHUSD", "GER40Cash", "US100Cash", "US30Cash", "US500Cash", "NETH25Cash", "OILCash"]
    timeframe: Literal["M1", "M3", "M5", "M15", "M30", "H1", "H2", "H4", "H8", "D1"]
    candles: list[Candle] = Field(min_length=50, max_length=300)


class CandleBatch(BaseModel):
    environment: Literal["demo"]
    broker_server: str
    series: list[CandleSeries] = Field(min_length=1, max_length=100)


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


def spread_limit_for_symbol(symbol: str) -> float | None:
    try:
        configured = json.loads(os.getenv("MAX_SPREAD_BPS_BY_SYMBOL", "{}"))
        if not isinstance(configured, dict):
            return None
        value = configured.get(symbol)
        if isinstance(value, bool):
            return None
        limit = float(value)
        return limit if math.isfinite(limit) and limit > 0 else None
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def quote_quality(quote: dict | None, now: datetime, max_spread_bps: float | None) -> dict:
    if not quote:
        return {"fresh": False, "status": "QUOTE_MISSING", "spread_bps": None}

    age = (now - quote["time_utc"]).total_seconds()
    if age < 0 or age > QUOTE_MAX_AGE_SECONDS or quote["ask"] < quote["bid"]:
        return {"fresh": False, "status": "QUOTE_STALE_OR_INVALID", "spread_bps": None}

    midpoint = (quote["ask"] + quote["bid"]) / 2
    if midpoint <= 0:
        return {"fresh": False, "status": "QUOTE_INVALID", "spread_bps": None}

    spread_bps = ((quote["ask"] - quote["bid"]) / midpoint) * 10000
    if max_spread_bps is None:
        return {"fresh": True, "status": "SPREAD_LIMIT_UNCONFIGURED", "spread_bps": round(spread_bps, 4)}

    if spread_bps > max_spread_bps:
        return {"fresh": True, "status": "SPREAD_TOO_WIDE", "spread_bps": round(spread_bps, 4)}

    return {"fresh": True, "status": "ACCEPTABLE", "spread_bps": round(spread_bps, 4)}


def ema(values: list[float], period: int) -> float:
    multiplier = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = (value * multiplier) + (result * (1 - multiplier))
    return result


@app.on_event("startup")
async def start_background_services():
    restored = await asyncio.to_thread(
        load_candles, SYMBOLS, list(TIMEFRAME_MAX_AGE.keys())
    )

    if restored is None:
        logging.warning(
            "Historical candles could not be restored; starting without restored history."
        )
    else:
        restored_series = 0
        for symbol, frames in restored.items():
            for timeframe, candles in frames.items():
                latest_candles.setdefault(symbol, {})[timeframe] = candles[-300:]
                restored_series += 1

        logging.info(
            "Historical candle restoration completed: %s series.",
            restored_series,
        )

    start_telegram_tasks(app)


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
        "time_utc": now,
    }


@app.get("/api/markets", response_model=list[MarketStatus])
def markets(x_web_api_token: str | None = Header(default=None)):
    authorize_web_api(x_web_api_token)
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

@app.get("/api/signals")
def signals(x_web_api_token: str | None = Header(default=None)):
    authorize_web_api(x_web_api_token)
    now = datetime.now(timezone.utc)
    output = []
    for symbol in SYMBOLS:
        quote = latest_quotes.get(symbol)
        quote_check = quote_quality(quote, now, spread_limit_for_symbol(symbol))
        if not quote_check["fresh"] or quote_check["status"] == "SPREAD_LIMIT_UNCONFIGURED":
            reason = (
                "XM quote feed is missing, stale or invalid."
                if not quote_check["fresh"]
                else "A per-instrument maximum spread threshold has not been configured; signal publication is blocked."
            )
            for timeframe in TIMEFRAME_MAX_AGE:
                output.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "status": "DATA_UNAVAILABLE",
                    "direction": None,
                    "reason": reason,
                    "spread_status": quote_check["status"],
                    "spread_bps": quote_check["spread_bps"],
                    "entry": None,
                    "stop_loss": None,
                    "take_profits": [],
                    "risk_reward": [],
                    "order_execution_enabled": False,
                })
            continue

        frames = latest_candles.get(symbol, {})
        for timeframe, max_age in TIMEFRAME_MAX_AGE.items():
            candles = frames.get(timeframe, [])
            item = {
                "symbol": symbol, "timeframe": timeframe, "status": "NO_TRADE",
                "direction": None, "reason": "Waiting for sufficient fresh XM MT5 candles.",
                "trend": "UNKNOWN", "entry": None, "stop_loss": None,
                "take_profits": [], "risk_reward": [], "spread_status": quote_check["status"],
                "spread_bps": quote_check["spread_bps"], "order_execution_enabled": False,
            }
            if quote_check["status"] == "SPREAD_TOO_WIDE":
                item["status"] = "WAIT"
                item["reason"] = "Current XM bid/ask spread exceeds the configured per-instrument limit."
                output.append(item)
                continue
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
            rsi = 100.0 if avg_loss == 0 and avg_gain > 0 else 50.0 if avg_loss == 0 else 100 - (100 / (1 + avg_gain/avg_loss))
            item["rsi14"] = round(rsi, 2)
            cross_up = closes[-2] <= previous_fast and closes[-1] > fast
            cross_down = closes[-2] >= previous_fast and closes[-1] < fast
            direction = "BUY" if trend == "BULLISH" and cross_up and 50 <= rsi <= 70 else "SELL" if trend == "BEARISH" and cross_down and 30 <= rsi <= 50 else None
            if direction:
                fib = fibonacci_trade_plan(candles, direction)
                item["fibonacci"] = fib
                if fib.get("valid"):
                    item.update(
                        status="CONFIRMED_BUY_SETUP" if direction == "BUY" else "CONFIRMED_SELL_SETUP",
                        direction=direction, entry=fib["entry"], stop_loss=fib["stop_loss"],
                        take_profits=fib["take_profits"], risk_reward=fib["risk_reward"],
                        reason="Timeframe EMA20/EMA50 trend, EMA20 pullback cross, RSI14 and Fibonacci confirmation.",
                    )
                else:
                    item.update(status="WAIT", reason="Directional confirmation found, but Fibonacci entry validation is not satisfied.")
            else:
                item["reason"] = "No complete trend, pullback and RSI confirmation on this timeframe."
            output.append(item)
    return {
        "signals": output,
        "strategy": "Independent EMA20/EMA50 trend + EMA20 pullback cross + RSI14 + Fibonacci confirmation on each timeframe",
        "disclaimer": "Experimental demo monitoring only; informational plans are not validated trade instructions. No order is placed.",
        "order_execution_enabled": False,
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
    if not candle_fresh:
        return {"symbol": symbol, "timeframe": timeframe, "status": "DATA_UNAVAILABLE",
                "reason": "Verified XM MT5 candles are missing or stale for this timeframe.",
                "candles": [], "quote": None, "pivots": None, "fibonacci": None,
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
