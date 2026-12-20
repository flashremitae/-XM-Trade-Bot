# XM Trade Bot — Demo Auto-Trading Safety Plan

## Current verified baseline
- The FastAPI service accepts authenticated quote and candle batches from the Windows bridge.
- The current backend stores market data in process memory.
- The current strategy endpoint calculates an experimental H1 EMA 50/200 trend plus M15 EMA 50 close-cross and RSI 14 filter.
- The Windows bridge verifies the XM demo server and currently sends market data only.
- Order execution is explicitly disabled. No order placement, modification, or close operation is implemented.

## Required architecture before any demo order is enabled
1. Keep the Windows MT5 terminal as the only component allowed to call the MT5 trading API.
2. Keep the public web dashboard read-only. It must never receive broker credentials or the bridge token.
3. Add a separately authenticated command channel between backend and Windows executor, using short-lived, signed, one-time command IDs.
4. The Windows executor must independently verify the account is still DEMO and the exact expected XM server before every order action.
5. Fail closed when quote/candle timestamps are stale, future-dated, incomplete, or inconsistent. Do not relax current freshness validation to make the dashboard appear connected.
6. Persist orders, positions, execution results, and risk state in durable storage before enabling restart-safe automation. In-memory state is not sufficient.

## Entry safeguards
- Start with demo-only mode and an explicit operator enable switch.
- Calculate volume from broker symbol contract/tick specifications and a configured maximum risk amount; never assume a universal pip value or lot step.
- Require a broker-valid protective stop-loss before entry.
- Validate spread, market session, minimum/maximum volume, volume step, margin, stop distance, and free margin.
- Use a unique idempotency key per strategy/symbol/closed candle so retries cannot create duplicate orders.
- Limit concurrent positions and daily realized-plus-floating drawdown.
- Reject entries if the PC clock/feed timestamp is not trustworthy or if the bridge heartbeat is lost.

## Market-behaviour exits
Each position must have server-side protective SL/TP where supported, plus a monitored strategy exit:
- Close on protective stop-loss or take-profit execution.
- Close on a confirmed opposite trend/entry signal or explicit strategy invalidation.
- Optionally use a trailing stop that can tighten protection but never widen risk.
- Do not keep a losing trade open solely in hope of recovery.
- Do not increase size, average down, or open recovery trades to offset losses.
- If the executor disconnects, broker-side SL/TP remain the primary protection; alert the operator and block new entries.

## Emergency controls
- **Pause entries:** prevent new positions while continuing to monitor/manage existing positions.
- **Close all demo positions:** separate, explicit action with confirmation and a complete execution report.
- Daily loss lockout must prevent new entries until the next configured trading day and require a clear status in the dashboard.

## Validation gates
1. Timestamp and market freshness tests pass across all configured symbols.
2. Strategy signals are calculated only from closed candles and are reproducible from stored candle data.
3. Unit tests cover risk sizing, symbol specifications, SL/TP distances, spread rejection, stale data, duplicate commands, and reversal exits.
4. Demo execution is first tested with a single symbol and minimum broker-valid volume.
5. Order requests are checked before submission; every result is reconciled against actual MT5 positions/deals.
6. Test network loss, process restart, rejected orders, partial fills, market closure, and emergency pause/close.
7. Keep automation disabled until all gates pass and the operator explicitly enables demo mode.

## Explicit exclusions
- No live-account trading.
- No guarantee of profitability.
- No automatic switch from demo to live.
- No weakening timestamp validation to bypass feed problems.
