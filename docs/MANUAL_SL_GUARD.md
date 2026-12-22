# MT5 portfolio floating-loss guardian

A separate Windows-only, read-only monitor for the expected XM demo account. It monitors **all open positions** (manual and EA positions) together. It never opens, closes, or modifies any position and does not set or change stop-loss or take-profit levels.

## Default settings
- `MANUAL_SL_GUARD_ENABLED=false` — disabled until explicitly enabled by the user.
- `MANUAL_SL_GUARD_LOSS_PERCENT=5.0` — maximum aggregate floating-loss alert threshold as a percentage of current account equity.
- `MANUAL_SL_GUARD_POLL_SECONDS=2`
- Expected server: `XMGlobalMU-MT5 2`
- Demo account is checked before monitoring.

## Calculation
The threshold is recalculated on every scan as:

`current account equity × 5.0 / 100`

Aggregate floating loss is the sum of the negative floating P/L (profit plus swap) of each open position. Profitable positions do not offset losing positions. The monitor reports the current loss, threshold, and remaining allowance. It alerts when the aggregate reaches or exceeds the threshold and reports recovery when it falls below it.

This is an alert threshold, not a guaranteed maximum loss or a stop-loss. Gaps, slippage, and fast market moves can cause losses to exceed it. The monitor does not automatically close positions or alter SL/TP. It is independent of the read-only market-data bridge.
