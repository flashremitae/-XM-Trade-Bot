import os
import secrets
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="XM Trade Bot API",
    version="0.2.0",
    description="Demo-only API with read-only MT5 market-data ingestion. No order execution.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

QUOTE_MAX_AGE_SECONDS = 20
latest_quotes: dict[str, dict] = {}


class MarketStatus(BaseModel):
    symbol: str
    display_name: str
    status: Literal["disconnected", "connected"]
    bid: float | None = None
    ask: float | None = None
    time_utc: datetime | None = None
    source: str


class QuoteUpdate(BaseModel):
    symbol: Literal["GOLD", "BTCUSD"]
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    time_utc: datetime


class QuoteBatch(BaseModel):
    environment: Literal["demo"]
    broker_server: str
    quotes: list[QuoteUpdate] = Field(min_length=1, max_length=2)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "xm-trade-bot-api",
        "environment": "demo-only",
        "mt5_connected": any(
            (datetime.now(timezone.utc) - q["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS
            for q in latest_quotes.values()
        ),
        "order_execution_enabled": False,
        "time_utc": datetime.now(timezone.utc),
    }


@app.get("/api/markets", response_model=list[MarketStatus])
def markets():
    now = datetime.now(timezone.utc)
    results = []
    for symbol, display_name in (
        ("GOLD", "Gold / XAUUSD"),
        ("BTCUSD", "Bitcoin / US Dollar"),
    ):
        quote = latest_quotes.get(symbol)
        fresh = bool(
            quote
            and 0 <= (now - quote["time_utc"]).total_seconds() <= QUOTE_MAX_AGE_SECONDS
        )
        results.append(
            MarketStatus(
                symbol=symbol,
                display_name=display_name,
                status="connected" if fresh else "disconnected",
                bid=quote["bid"] if fresh else None,
                ask=quote["ask"] if fresh else None,
                time_utc=quote["time_utc"] if fresh else None,
                source="XM MT5 demo terminal (read-only)" if fresh else "XM MT5 bridge disconnected or quote stale",
            )
        )
    return results


@app.post("/internal/mt5/quotes")
def receive_quotes(payload: QuoteBatch, authorization: str | None = Header(default=None)):
    expected = os.getenv("MT5_BRIDGE_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="MT5 bridge ingestion is not configured")
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if payload.broker_server != "XMGlobalMU-MT5 2":
        raise HTTPException(status_code=403, detail="Unexpected XM demo server")
    now = datetime.now(timezone.utc)
    accepted = 0
    for quote in payload.quotes:
        timestamp = quote.time_utc
        if timestamp.tzinfo is None:
            raise HTTPException(status_code=422, detail="Quote timestamps must include a timezone")
        age = (now - timestamp.astimezone(timezone.utc)).total_seconds()
        if age < -5 or age > QUOTE_MAX_AGE_SECONDS:
            continue
        if quote.ask < quote.bid:
            continue
        latest_quotes[quote.symbol] = {
            "bid": quote.bid,
            "ask": quote.ask,
            "time_utc": timestamp.astimezone(timezone.utc),
        }
        accepted += 1
    return {
        "accepted": accepted,
        "order_execution_enabled": False,
        "time_utc": now,
    }
