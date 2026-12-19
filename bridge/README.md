# XM MT5 read-only market-data bridge

This is a **market-data-only** bridge for the XM demo terminal. It does not place, modify, or close orders.

## Requirements

- Windows PC or Windows VPS (the official Python MetaTrader5 package connects to a local Windows MT5 desktop terminal).
- XM MT5 desktop terminal logged in to the demo server `XMGlobalMU-MT5 2`.
- GOLD and BTCUSD visible/available in Market Watch.
- Python installed on Windows.

## Configure the backend (Codespaces)

Set an environment variable named `MT5_BRIDGE_TOKEN` to a long random secret. Do not commit it to GitHub or paste it into chat. Restart the FastAPI backend after setting it.

The backend accepts quotes only at `POST /internal/mt5/quotes` with a Bearer token. Quotes older than 20 seconds are shown as disconnected. The API refuses an unexpected broker server.

## Run the bridge on Windows

Open PowerShell in this folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
$env:XM_BOT_API_URL = "https://YOUR-CODESPACE-8000.app.github.dev"
$env:MT5_BRIDGE_TOKEN = "YOUR_SAME_SECRET"
py .\mt5_readonly_bridge.py
```

Replace the URL with the actual forwarded port 8000 URL. Set the token locally in the shell; never commit it.

The bridge checks that the terminal is logged into `XMGlobalMU-MT5 2` and that the account is demo mode before sending any data. Keep the MT5 desktop terminal open.

## Current limitations

- This bridge cannot run inside Android Expo Go or a Linux Codespace because the MetaTrader5 Python package requires a compatible local Windows MT5 terminal.
- It sends only GOLD and BTCUSD bid/ask quotes.
- It has no trading/order functions. The backend continues to report `order_execution_enabled: false`.
- Use a protected backend deployment and rotate the bridge token if it is exposed. Do not leave a quote-ingestion endpoint publicly usable without its token.
