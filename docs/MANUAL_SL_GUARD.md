# Manual MT5 stop-loss guardian

A separate Windows-only helper for manual positions. It never opens orders and never changes EA-owned positions (non-zero MT5 magic number).

## Safe defaults
- `MANUAL_SL_GUARD_ENABLED=false`
- `MANUAL_SL_GUARD_DRY_RUN=true`
- `MANUAL_SL_GUARD_RISK_PERCENT=0.5`
- Expected server: `XMGlobalMU-MT5 2`
- Demo account is checked on every scan.

The guardian skips positions that already have an SL. For an unprotected manual position it estimates risk from account equity, volume, tick size and tick-value-loss. If broker minimum stop distance, price, or symbol specifications prevent a stop within the risk cap, it raises an alert and does not guess. It checks the request and re-reads the position after a change. Slippage/gaps can still make realized loss exceed the estimate.

Do not enable this until dry-run output has been reviewed on the user's PC. This tool is independent of the read-only market-data bridge.
