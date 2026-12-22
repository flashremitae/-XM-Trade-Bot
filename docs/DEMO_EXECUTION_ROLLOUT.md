# XM Trade Bot — Demo execution rollout

## Phase 1: risk engine (this change)
- Adds broker-specification-based position sizing using tick size, loss tick value, volume minimum/maximum and volume step.
- Rounds volume DOWN and rejects a broker minimum lot if it would exceed the 0.5% equity risk budget.
- Adds fail-closed entry gates for DEMO account mode, exact XM server, XM-only fresh data, closed-candle signal, mandatory SL, minimum 1.5 reward/risk, 2% daily loss lockout and maximum two concurrent positions.
- Requires every strategy to define a valid retest zone and confirm the price reaction after the retest. No market-chasing/FOMO entries: if price runs without a valid retest, skip the trade. Strategy-specific adapters must define the zone and confirmation pattern; the shared execution gate blocks entries unless both are true.
- Keeps the 5% aggregate floating-loss guard dynamic from current equity and alert-only. It cannot close or modify positions.
- Both demo and live execution switches default to false; live execution is hard-rejected.

## Phase 2: durable command and reconciliation channel (required before order_send)
The current backend has no durable execution queue and its market state is partly in process memory. Do not call MT5 order_send until all of the following exist and pass tests:
1. Supabase tables/RPCs for one-time execution intents, broker order/deal reconciliation, daily risk state and audit events, with unique idempotency constraints.
2. A separately authenticated Windows executor channel using short-lived signed commands; never expose broker credentials or bridge token to the web client.
3. Executor-side account/server/demo verification immediately before every order, symbol-specification refresh, spread/stop-distance/free-margin checks and order_check before order_send.
4. Restart-safe position/deal reconciliation, duplicate prevention, rejected/partial-fill handling and broker-side SL/TP verification.
5. Independent tests for disconnection, stale/future data, clock drift, market closure, duplicate delivery, process restart, rejected orders and emergency pause.

## Fixed policy
- Demo account only, server `XMGlobalMU-MT5 2`.
- Planned risk: 0.5% of current equity per trade.
- Daily loss lockout: 2% of day-start equity.
- Maximum concurrent positions: 2.
- Aggregate floating-loss alert: 5% of current equity, alert-only; no automatic close or position modification.
- Mandatory protective SL; minimum planned reward/risk 1.5.
- No averaging down or recovery sizing.
- BiQuote is chart-reference-only and can never authorize a signal or order.
- Live execution remains disabled and no automatic demo switch is enabled by this phase.
