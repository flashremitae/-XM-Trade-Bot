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

The backend needs to remain available while the market-data bridge is running. Configure private `MT5_BRIDGE_TOKEN` and `WEB_API_TOKEN` environment variables before exposing the service. The same `WEB_API_TOKEN` must be set in Vercel; it is sent only from server-side website routes. If it is missing, subscriber market-data endpoints fail closed with HTTP 503.

## Data flow

The Windows-only `windows_mt5_bridge.py` connects to the XM MT5 desktop terminal logged into the demo server `XMGlobalMU-MT5 2`. It sends bid/ask quotes and completed OHLC candles for ten instruments and ten timeframes to the protected ingestion endpoints.

- Instruments: GOLD, SILVER, BTCUSD, ETHUSD, GER40Cash, US100Cash, US30Cash, US500Cash, NETH25Cash and OILCash.
- Timeframes: M1, M3, M5, M15, M30, H1, H2, H4, H8 and D1.
- The still-forming candle is excluded from signal calculations.
- The current backend stores the latest quotes/candles in process memory. The bridge must keep running and will repopulate recent candles after a backend restart.

## Endpoints

- `GET /health` — backend health and whether any XM quote is fresh.
- `GET /api/markets` — quote freshness for each supported instrument; requires `X-Web-Api-Token`.
- `GET /api/chart/{symbol}?timeframe=M15` — candles, quote, previous-daily standard pivots and Fibonacci context; requires `X-Web-Api-Token`.
- `GET /api/signals` — independent experimental BUY/SELL/WAIT calculations; requires `X-Web-Api-Token`.
- `POST /internal/mt5/quotes` and `POST /internal/mt5/candles` — protected bridge ingestion endpoints.

## Safety and data integrity

- Signals are informational and experimental; they are not validated trading instructions.
- No order placement, modification or closing is implemented. `order_execution_enabled` is always false.
- Missing or stale candles or quotes must produce WAIT / DATA_UNAVAILABLE, never invented prices. Confirmed signals are blocked when a per-instrument spread threshold is missing or the live spread exceeds its configured limit.
- Configure MAX_SPREAD_BPS_BY_SYMBOL as a JSON object keyed by exact XM symbol, with each value a verified maximum spread in basis points. Leave it empty until the limits are confirmed; the signal engine then fails closed.
- TradingView widgets can display TradingView-provided data, but TradingView does not offer a general raw market-data API for backend signal calculations. The signal engine uses the XM MT5 feed.
- This API currently uses in-memory market state, not durable historical storage. Do not treat it as production-ready until persistent storage, uptime, signal lifecycle monitoring and strategy validation are completed.
- Configure `WEB_ALLOWED_ORIGINS` as a comma-separated list of trusted website origins. Do not use a wildcard in production.
- The mobile app currently calls market endpoints directly and does not yet have Supabase subscriber authentication; it must be updated before it can consume protected chart/signal endpoints.
- Never commit broker passwords, investor passwords, bridge tokens or API secrets.
