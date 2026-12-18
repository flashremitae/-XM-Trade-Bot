from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="XM Trade Bot API",
    version="0.1.0",
    description="Demo-only control API scaffold. No MT5 execution is connected.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to the app's trusted origin before deployment.
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


class MarketStatus(BaseModel):
    symbol: str
    display_name: str
    status: Literal["disconnected", "connected"]
    bid: float | None = None
    ask: float | None = None
    time_utc: datetime | None = None
    source: str


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "xm-trade-bot-api",
        "environment": "demo-only",
        "mt5_connected": False,
        "order_execution_enabled": False,
        "time_utc": datetime.now(timezone.utc),
    }


@app.get("/api/markets", response_model=list[MarketStatus])
def markets():
    # Deliberately return disconnected until a trusted XM MT5 terminal bridge
    # supplies broker-specific quotes. Never substitute guessed or stale prices.
    return [
        MarketStatus(
            symbol="GOLD",
            display_name="Gold / XAUUSD",
            status="disconnected",
            source="XM MT5 bridge not connected",
        ),
        MarketStatus(
            symbol="BTCUSD",
            display_name="Bitcoin / US Dollar",
            status="disconnected",
            source="XM MT5 bridge not connected",
        ),
    ]
