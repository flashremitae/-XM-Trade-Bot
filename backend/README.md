# XM Trade Bot API

FastAPI service for read-only XM demo market data and experimental automated signal calculations. No broker order execution is enabled.

## Run in GitHub Codespaces / Linux

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

The backend needs to remain available while the market-data bridge is running. Configure a private `MT5_BRIDGE_TOKEN` environment variable before exposing the service.

## Data flow

The Windows-only `windows_mt5_bridge.py` connects to the XM MT5 desktop terminal logged into the demo server `XMGlobalMU-MT5 2`. It sends bid/ask quotes and completed OHLC candles for seven instruments on M15 and H1. It also sends D1 candles internally for previous-day pivot calculations; D1 is not a selectable chart or signal timeframe.

- Instruments: GOLD, SILVER, BTCUSD, ETHUSD, GER40Cash, US100Cash and US30Cash.
- Supported chart and signal timeframes: M15 and H1.
- D1 candles are ingested internally only to calculate previous-day pivot levels; they are not exposed as a selectable chart or signal timeframe.
- The still-forming candle is excluded from signal calculations.
- The current backend stores the latest quotes/candles in process memory. The bridge must keep running and will repopulate recent candles after a backend restart.

## Endpoints

- `GET /health` — backend health and whether any XM quote is fresh.
- `GET /api/markets` — quote freshness for each supported instrument.
- `GET /api/chart/{symbol}?timeframe=M15` — candles, quote, previous-daily standard pivots and Fibonacci context for a chart.
- `GET /api/signals` — independent experimental BUY/SELL/WAIT calculations for each instrument/timeframe.
- `POST /internal/mt5/quotes` and `POST /internal/mt5/candles` — protected bridge ingestion endpoints.

## Safety and data integrity

- Signals are informational and experimental; they are not validated trading instructions.
- No order placement, modification or closing is implemented. `order_execution_enabled` is always false.
- Missing or stale data must produce WAIT / DATA_UNAVAILABLE, never invented prices.
- TradingView widgets can display TradingView-provided data, but TradingView does not offer a general raw market-data API for backend signal calculations. The signal engine uses the XM MT5 feed.
- This API currently uses in-memory market state, not durable historical storage. Do not treat it as production-ready until persistent storage, uptime, signal lifecycle monitoring and strategy validation are completed.
- Never commit broker passwords, investor passwords, bridge tokens or API secrets.
