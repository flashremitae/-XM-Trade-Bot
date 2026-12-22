# XM MT5 read-only market-data bridge

The current full-market bridge is `windows_mt5_bridge.py` in the repository root. The older `bridge/mt5_readonly_bridge.py` is retained for reference and is not the active full-instrument feed.

## What the current bridge sends

- XM demo quotes (bid/ask) for GOLD, SILVER, BTCUSD, ETHUSD, GER40Cash, US100Cash and US30Cash.
- Completed OHLC candles for M15 and H1 chart/signal timeframes, plus D1 internally for previous-day pivot calculations.
- The still-forming MT5 candle is deliberately excluded so automated setups use completed bars only.
- Read-only market data only. It contains no order placement, modification or close calls.

## Requirements

- A Windows PC or Windows VPS with the XM MT5 desktop terminal installed and running.
- XM demo account logged in to server `XMGlobalMU-MT5 2`.
- Python for Windows, plus the packages in `bridge/requirements.txt`.
- A continuously available FastAPI backend URL.

## Backend configuration

Set `MT5_BRIDGE_TOKEN` as a private backend environment variable. Use a long random value. Never commit it or paste it into chat. Set `XM_BOT_API_URL` to the backend's base URL on the Windows machine.

## Run on Windows

From the repository root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r bridge/requirements.txt
$env:XM_BOT_API_URL = "https://YOUR-BACKEND.example.com"
$env:MT5_BRIDGE_TOKEN = "YOUR_PRIVATE_TOKEN"
py .\windows_mt5_bridge.py
```

Keep the XM MT5 terminal and bridge process running. The bridge verifies the expected demo server and demo account mode before sending any data.

## Important limitations

- The standard MetaTrader5 Python package requires a compatible local Windows MT5 terminal. It does not run inside Android or a Linux-only Codespace.
- The current backend keeps the latest quotes and candles in process memory. It must be continuously available and the bridge repopulates its recent candle history after a restart.
- A TradingView embed can display TradingView-provided charts, but TradingView does not provide a general raw-data API for our backend signal engine. The automated signals therefore use the verified XM MT5 feed, not scraped TradingView data.
- If the bridge or quote feed is disconnected/stale, the website must show data unavailable / wait and must not fabricate a price or signal.
- `order_execution_enabled` remains false. No broker orders are sent.
