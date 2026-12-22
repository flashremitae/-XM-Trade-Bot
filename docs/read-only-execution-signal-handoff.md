# Read-only execution signal handoff

This milestone adds a narrowly scoped, authenticated, read-only candidate feed for the future Windows MT5 worker.

## Endpoint

- `GET /internal/execution/candidates`
- Header: `X-Execution-Worker-Token: <secret>`
- Configure the secret as `XM_EXECUTION_WORKER_TOKEN` only when the worker is ready to connect.
- The endpoint returns only confirmed strategy setups whose completed-candle timestamp and quote timestamp pass the configured freshness limits.
- Each candidate includes the signal snapshot, matching quote timestamp, approved XM demo server label, and demo environment label.

## Mandatory worker-side checks

The Windows worker must independently:
1. Confirm the connected MT5 account is demo mode on `XMGlobalMU-MT5 2`.
2. Re-check candle and quote timestamps against current UTC time.
3. Re-check bid/ask, symbol, direction, entry, SL and TP.
4. Apply `backend.execution_policy` and broker tick/volume specifications.
5. Reject duplicates and stale/replayed candidates before any future order submission.

## Safety boundary

- This endpoint is read-only and never calls MetaTrader5 or `order_send`.
- The response always declares `order_submission_enabled: false`.
- Keep `XM_EXECUTION_ENABLED` and `XM_EXECUTION_ENVIRONMENT` unset on Render.
- Do not add an execution token to Render until the Windows worker is ready for authenticated read-only integration.
- Real-account execution remains prohibited. Demo execution still requires a separate, reviewed worker implementation and end-to-end tests.
