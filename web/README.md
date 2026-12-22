# XM Trading Signals Website

The public marketing landing page is implemented in the Next.js app.

## Current website stage

- Public homepage with product overview, ten XM instruments, scalping and holding analysis descriptions, membership explanation, and risk disclosures.
- Public preview deliberately does not display fabricated quotes, live chart candles, signal entries, targets, or performance.
- Subscriber sign-in, registration, payment submission, and subscriber-only APIs are not enabled yet. The membership section clearly indicates setup is in progress.
- Do not collect payments or share a claim of active subscriber access until authentication and server-side subscription enforcement are implemented and tested.

## Deploy preview to Vercel

1. Import this GitHub repository into Vercel.
2. Set **Root Directory** to `web`.
3. Use the default Next.js build settings.
4. Deploy the `feature/subscriber-signals-platform` branch as a preview deployment.
5. Do not route the production domain to this branch until the authentication, subscription, and protected API stages pass testing.

## Next implementation stage

Connect a persistent authentication/database provider. The recommended option is Supabase Auth + Postgres, with server-side session validation, email verification, admin roles, monthly subscription records, manual payment submissions, audit logs, and row-level security. Subscriber charts and signal APIs must verify an active subscription server-side on every request.

## Market-data and execution safeguards

- The dashboard exposes M15 and H1 as its only selectable chart and signal timeframes.
- D1 candles are ingested internally only for previous-day pivot calculations; they are not exposed as a chart timeframe.
- The backend stores feed state in process memory.
- The Windows MT5 bridge remains read-only and demo-only.
- Telegram subscriber delivery must be redesigned around verified subscriber chats and active subscription checks.
- No broker order placement, modification, or closing code is included in this website phase.
