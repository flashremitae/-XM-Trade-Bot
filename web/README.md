# XM Trade Bot Web Dashboard

This is the first responsive Next.js dashboard foundation.

## Deploy to Vercel
1. Import this GitHub repository into Vercel.
2. Set **Root Directory** to `web`.
3. Use the default Next.js build settings.
4. Add `XM_BOT_API_URL` only after the backend endpoint is deployed and protected.
5. Enable Vercel Deployment Protection (or configure a real server-side authentication provider) before sharing the URL.

The dashboard deliberately displays disconnected/unknown states until validated backend data is integrated. It does not invent prices, balances, signals, or positions.

## Current limitations
- No login/authentication implementation yet; Vercel Deployment Protection must be enabled before public exposure.
- No live chart library or candle endpoint integration yet.
- No order-placement or position-closing endpoint exists yet.
- Auto trading remains disabled.
- The existing MT5 bridge is read-only and must remain so until the execution service has separate demo-account verification, risk checks, idempotency, and reconciliation tests.
