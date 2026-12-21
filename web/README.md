# XM Trading Signals Website

The Next.js website provides public product information and a protected subscriber workspace.

## Subscription implementation status

The review/admin-subscription-security branch contains the first implementation of:
- Supabase Auth session checks on the server.
- Database-backed administrator access using the existing app_roles table.
- Monthly subscription entitlements and manual payment-reference review.
- Row-level security policies and an administrator audit log.
- Server-side subscription checks for the dashboard, chart API and signal API.
- Administrator bypass of the subscription requirement.

This implementation is not production-ready until its SQL migration has been reviewed and applied, the environment secrets are configured, and the automated build/tests pass. Do not collect payments or activate paid subscribers before these steps.

## Required environment variables

Set these in the Vercel project as server-side variables (never prefix the token with NEXT_PUBLIC_):
- NEXT_PUBLIC_SUPABASE_URL
- NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
- XM_BOT_API_URL
- WEB_API_TOKEN — a long random secret shared privately with the FastAPI service. Do not commit or paste this value into chat.

The backend must have the exact same WEB_API_TOKEN. The website chart and signal proxy routes send it server-to-server; it is never sent to browser JavaScript.

## Deploy preview to Vercel

1. Set Root Directory to web.
2. Use the default Next.js build settings.
3. Deploy a preview branch for validation.
4. Do not route the production domain to this branch until the migration, access-control tests, API token configuration and build pass.

## Market-data and execution safeguards

- Market data is sourced from the XM MT5 demo bridge.
- The Windows bridge remains read-only and demo-only.
- The FastAPI market-data endpoints require the private X-Web-Api-Token header. Direct unauthenticated access must fail closed.
- The mobile app currently calls the backend directly and must be migrated to authenticated subscriber access before it can read protected market data.
- No broker order placement, modification, or closing code is included.
- The backend in-memory market state and signal lifecycle still require production-grade persistence and validation.
