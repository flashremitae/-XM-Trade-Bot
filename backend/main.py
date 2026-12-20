import os
import secrets
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.telegram_bot import start_telegram_tasks, stop_telegram_tasks
from backend.strategy import fibonacci_trade_plan

app = FastAPI(
    title="XM Trade Bot API",
    version="0.3.0",
    description="Demo-only read-only XM market data and strategy monitoring. No order execution.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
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


def ema(values: list[float], period: int) -> float:
    multiplier = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = (value * multiplier) + (result * (1 - multiplier))
    return result


@app.on_event("startup")
async def start_background_services():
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
def markets():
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
def signals():
    now = datetime.now(timezone.utc)
    output = []
    for symbol in SYMBOLS:
        frames = latest_candles.get(symbol, {})
        h1, m15 = frames.get("H1", []), frames.get("M15", [])
        item = {
            "symbol": symbol, "status": "NO_TRADE", "direction": None,
            "reason": "Waiting for sufficient fresh H1 and M15 candles.",
            "h1_trend": "UNKNOWN", "m15_confirmation": "UNKNOWN",
            "rsi14": None, "order_execution_enabled": False,
        }
        if len(h1) >= 205 and len(m15) >= 60:
            h1_age = (now - h1[-1]["time_utc"]).total_seconds()
            m15_age = (now - m15[-1]["time_utc"]).total_seconds()
            if 0 <= h1_age <= 7200 and 0 <= m15_age <= 1800:
                hc = [c["close"] for c in h1]
                mc = [c["close"] for c in m15]
                h1_fast, h1_slow = ema(hc, 50), ema(hc, 200)
                m15_fast = ema(mc, 50)
                prev_fast = ema(mc[:-1], 50)
                changes = [mc[i] - mc[i-1] for i in range(1, len(mc))]
                gains = [max(x, 0.0) for x in changes[-14:]]
                losses = [max(-x, 0.0) for x in changes[-14:]]
                avg_gain, avg_loss = sum(gains)/14, sum(losses)/14
                rsi = 100.0 if avg_loss == 0 and avg_gain > 0 else 50.0 if avg_loss == 0 else 100 - (100 / (1 + avg_gain/avg_loss))
                item["rsi14"] = round(rsi, 2)
                bullish, bearish = h1_fast > h1_slow, h1_fast < h1_slow
                item["h1_trend"] = "BULLISH" if bullish else "BEARISH" if bearish else "FLAT"
                cross_up = mc[-2] <= prev_fast and mc[-1] > m15_fast
                cross_down = mc[-2] >= prev_fast and mc[-1] < m15_fast
                direction = "BUY" if bullish and cross_up and 50 <= rsi <= 70 else "SELL" if bearish and cross_down and 30 <= rsi <= 50 else None
                if direction:
                    fib_plan = fibonacci_trade_plan(m15, direction)
                    item["fibonacci"] = fib_plan
                    if fib_plan.get("valid"):
                        item.update(status="CONFIRMED_BUY_SETUP" if direction == "BUY" else "CONFIRMED_SELL_SETUP", direction=direction,
                            mode="SCALPING", strategy_type="SCALPING", timeframe="M15",
                            reason="H1 EMA trend, M15 EMA cross, RSI14 and Fibonacci 50%-61.8% pullback confirmation.",
                            m15_confirmation="BULLISH_CROSS" if direction == "BUY" else "BEARISH_CROSS",
                            entry=fib_plan["entry"], stop_loss=fib_plan["stop_loss"], take_profits=fib_plan["take_profits"],
                            risk_reward=fib_plan["risk_reward"], fibonacci=fib_plan)
                    else:
                        item.update(status="WAIT", direction=None,
                            reason="EMA/RSI direction found, but Fibonacci confirmation is missing: " + fib_plan.get("reason","unavailable"),
                            m15_confirmation="WAIT_FOR_FIBONACCI")
                else:
                    item["m15_confirmation"] = "NO_CONFIRMED_SETUP"
                    item["reason"] = "No complete EMA/RSI directional confirmation."
            else:
                item["reason"] = "Candle data is stale; signal calculation is blocked."
        output.append(item)
    return {
        "signals": output,
        "strategy": "H1 EMA50/EMA200 trend + M15 EMA50 close-cross + RSI14 + Fibonacci pullback confirmation",
        "disclaimer": "Experimental demo monitoring only; informational plans are not validated trade instructions. No order is placed.",
        "order_execution_enabled": False,
    }

@app.get("/api/chart/{symbol}")
def chart_data(symbol: str, timeframe: str = "M15"):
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
    previous = candles[-2] if len(candles) >= 2 else candles[-1]
    high, low, close = previous["high"], previous["low"], previous["close"]
    pp = (high + low + close) / 3
    pivots = {"PP": pp, "R1": 2*pp-low, "S1": 2*pp-high,
              "R2": pp+(high-low), "S2": pp-(high-low),
              "R3": high+2*(pp-low), "S3": low-2*(high-pp)}
    return {"symbol": symbol, "timeframe": timeframe, "status": "CONNECTED",
            "trend": trend, "candles": candles,
            "quote": {"bid": quote["bid"], "ask": quote["ask"], "time_utc": quote["time_utc"]} if quote_fresh else None,
            "pivots": {k: round(v, 8) for k, v in pivots.items()},
            "fibonacci": fib, "order_execution_enabled": False}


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
    accepted = 0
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
            latest_candles.setdefault(series.symbol, {})[series.timeframe] = normalized[-300:]
            accepted += 1
    return {"accepted_series": accepted, "order_execution_enabled": False, "time_utc": now}
