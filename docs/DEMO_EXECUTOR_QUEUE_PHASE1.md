# Durable demo executor queue — phase 1

This phase introduces a durable, idempotent execution-intent queue and a narrow authenticated Windows polling channel.

## Safety boundary

- Demo account only: `XMGlobalMU-MT5 2`.
- Queue rows are restricted to the supported XM instruments and BUY/SELL intents.
- Unique idempotency key prevents duplicate queue insertion.
- Claim uses Postgres row locking with `SKIP LOCKED` and a short lease.
- Expired leases can be reclaimed only while an intent is still `claimed`; submitted/unknown intents are never automatically reissued.
- Queue table has RLS enabled and no anon/authenticated privileges. RPC execution is restricted to service_role.
- The Windows worker verifies account mode and exact broker server.
- **No MT5 order_send call exists in this phase.** The worker acknowledges intents as dry_run/rejected/unknown only.
- Demo execution remains disabled by default; live execution remains disabled and is not implemented.

## Deployment order

1. Review and merge this PR.
2. Apply the migration through the project's normal migration workflow.
3. Configure `MT5_EXECUTOR_TOKEN` and a separate `MT5_EXECUTOR_SIGNING_SECRET` (at least 32 random characters) on the API host and Windows PC. Do not reuse the read-only bridge token.
4. Keep `DEMO_EXECUTOR_ENABLED=false` until the deployment and claim/ack tests are complete.
5. Run the Windows worker with `EXECUTOR_DRY_RUN=true` and confirm it never submits orders.

## Still required before demo order submission

- Strategy-side intent creation after the universal retest confirmation and the risk gate.
- Executor-side fresh quote/candle and symbol-spec checks, margin and stop-distance checks, and MT5 `order_check`.
- Stable broker client identifier/comment and reconciliation after timeout/restart before any retry.
- Durable position/deal reconciliation, partial-fill handling, broker-side SL/TP verification, emergency pause, and integration tests against the user's demo terminal.

A queue claim or a `dry_run` acknowledgement is not a trade and must never be reported as one.
