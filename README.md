# XM Trade Bot

Private, demo-first project for an Android control dashboard and a separately hosted MT5 execution service.

## Current scope
- Android dashboard for GOLD and BTCUSD.
- Signal display and trade-monitoring interface.
- START / PAUSE / EMERGENCY STOP controls (interface foundation only).
- Telegram notification integration planned.
- MT5 execution is **not connected**. Real-money trading is out of scope.

## Safety
- Demo-only development. Never commit broker credentials or tokens.
- Keep order execution disabled until MT5 connectivity, broker symbol specifications, risk checks, notification-before-order flow, and failure handling have been independently tested.
- A phone cannot run the standard desktop MT5 Python integration by itself. A compatible Windows PC or VPS is required for execution; Android is the remote dashboard.

## Project layout
- `mobile/`: Expo React Native Android app.
- `backend/`: planned API and signal service.
- `docs/`: architecture and testing notes.
