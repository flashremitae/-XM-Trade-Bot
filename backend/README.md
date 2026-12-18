# XM Trade Bot API

Demo-only FastAPI scaffold for the Android dashboard.

## Run in GitHub Codespaces

From the repository root:

```bash
cd /workspaces/-XM-Trade-Bot
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Codespaces should offer to make port 8000 available. Keep it private unless you have a specific reason to make it public.

## Endpoints

- `GET /health` — confirms the API is running and explicitly reports MT5 disconnected and order execution disabled.
- `GET /api/markets` — returns GOLD and BTCUSD as disconnected until broker-specific quotes arrive from the XM MT5 bridge.

## Safety

This API does not connect to MetaTrader 5, retrieve live quotes, generate trade signals, or place/modify/close orders. Android MT5 cannot host the execution terminal. A compatible Windows MT5 terminal/bridge is required for broker-specific quotes and demo execution. Never put broker passwords, investor passwords, tokens, or API secrets in Git.
