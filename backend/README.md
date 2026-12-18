# Backend and MT5 bridge (planned)

The backend will host signal calculations, authenticated dashboard APIs, notification delivery, persistent bot state, and a Windows-hosted MT5 adapter.

## Mandatory safety requirements
- Demo account allowlist and explicit demo-mode verification.
- Execution disabled by default.
- Require successful pre-trade notification before any order request.
- Validate broker symbol metadata, volume steps, tick value, stop distances, spread, trading session, and filling mode from the connected terminal.
- Persist daily starting equity, realized and floating P/L, risk limits, position identifiers, and idempotency keys.
- Enforce mandatory stop loss, exposure limits, daily loss lockout, stale-data rejection, and emergency stop.
- Never accept broker passwords through the mobile app or commit secrets to Git.

A standard MT5 Python integration requires a compatible desktop terminal, normally on Windows. Android is the remote dashboard, not the MT5 execution host.
