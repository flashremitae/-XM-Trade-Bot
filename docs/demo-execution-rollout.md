# XM demo-only execution rollout

## Current status

The Windows execution-worker scaffold is now present, but it is strictly
**dry-run only**. It connects to the approved XM demo terminal, polls the
authenticated read-only candidate feed, checks account identity and terminal
permissions on every cycle, validates server-side freshness, and independently
checks the local MT5 tick and SL/TP geometry.

The worker contains no `order_send`, order modification, or position-closing
call. It logs validated candidates as `VALIDATED_DRY_RUN_ONLY`; no order can
be submitted by this version.

## Hard gates

- Worker requires `XM_EXECUTION_DRY_RUN=true` (default true).
- Worker refuses to start if `XM_EXECUTION_ENABLED=true`.
- Worker requires the dedicated `XM_EXECUTION_WORKER_TOKEN`.
- Account server must be exactly `XMGlobalMU-MT5 2`, trade mode must be
  `ACCOUNT_TRADE_MODE_DEMO (0)`, and login must be present.
- MT5 terminal and expert trading permissions must both be enabled.
- Server candidate must be confirmed, fresh, directional, and have valid SL
  and TP; the local terminal tick must be no older than 15 seconds.
- Local market price must still be bracketed by the candidate SL and TP.
- Any account mismatch, stale quote, malformed candidate, or API failure
  fails closed for that cycle.
- No real-account execution is supported.

## Remaining before any demo order placement

1. Add a durable backend execution-intent and acknowledgement protocol with
   unique idempotency keys and server-side kill switch.
2. Define and test broker-day realized/unrealized daily-loss accounting; the
   existing 2% daily lockout must be enforced using independently verified
   account history before an order can be sent.
3. Connect broker symbol specifications and the existing 0.5% risk sizing
   policy; reject if broker minimum volume exceeds the risk budget.
4. Enforce maximum two concurrent positions, including pending orders.
5. Add initial-order SL/TP verification, confirmed-fill reporting, restart
   recovery, duplicate prevention, and comprehensive integration tests.
6. Implement separately authorized position management (SL/TP, trailing,
   invalidation/reversal) and emergency-stop behavior. The 5% portfolio
   floating-loss guardian remains alert-only and must not close or modify
   positions.

## Activation policy

Do not set Render execution flags or disable dry-run. This worker is a
validation monitor only. Actual demo order placement requires a separate
reviewed change after all remaining controls and integration tests pass.
Real-account execution remains locked and requires separate explicit
authorization.
