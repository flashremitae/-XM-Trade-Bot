# XM demo-only execution rollout

## Current status

The strategy API and Windows market-data bridge are read-only. This change adds
a pure execution-policy module only. It does not import MetaTrader5, call
`order_send`, start a worker, or enable execution.

## Hard gates

- `XM_EXECUTION_ENABLED` defaults to false and must be explicitly true.
- `XM_EXECUTION_ENVIRONMENT` must explicitly equal `demo`.
- The connected account must report server `XMGlobalMU-MT5 2` and MT5
  `trade_mode == ACCOUNT_TRADE_MODE_DEMO (0)`.
- Real, unknown, or mismatched accounts are rejected.
- Every order requires a confirmed signal, explicitly fresh data, a valid
  executable quote, an SL, and a TP.
- Risk is capped at 0.5% of equity per trade using broker tick size/value.
- Daily loss lockout is 2% of equity; maximum concurrent positions is 2.
- If broker minimum volume exceeds the risk budget, reject the order. Never
  round volume up to the minimum.
- No automatic position close/modify behavior is included in this first stage.

## Required next integration stage

Implement the Windows-only MT5 worker and a backend-authenticated, durable
execution-intent/acknowledgement channel. The worker must independently verify
demo account identity on every reconnect, re-check quote freshness and risk
immediately before sending, attach SL/TP to the initial order request, use an
idempotency key, and report execution only after MT5 confirms the deal/order.
The backend must not expose an unauthenticated order-placement endpoint.

## Activation policy

Do not set the Render execution flags. Actual demo order placement remains
disabled until the Windows worker, durable intent protocol, position manager,
emergency-stop behavior, and integration tests are complete and reviewed.
