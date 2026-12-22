# XM Trading Signals — Subscriber Website Specification

## Product decision

Build a public-facing website with a subscriber-only trading intelligence workspace. Visitors can view the marketing pages and subscription information. Only users with an approved account and an active monthly subscription can access full charts, indicator workspaces, signals, target plans, and subscriber Telegram alerts.

**Phase 1 is market monitoring and informational signals only.** No broker order placement, modification, or closing is permitted. The existing Windows MT5 bridge remains read-only. Automated execution is a separate future phase after a paid VPS is available and independently tested.

## Confirmed business settings

- Payment method: manual payment with administrator verification.
- Subscription duration: monthly.
- Access: public landing pages; authenticated, authorised subscribers only for the full workspace.
- Instruments: GOLD, SILVER, BTCUSD, ETHUSD, GER40Cash, US100Cash, US30Cash.
- Analysis modes: scalping and holding/swing analysis.
- Notifications: Telegram signal lifecycle notifications for authorised subscribers.
- Execution: disabled; signals are not broker orders.

Subscription price, accepted payment rails, payment instructions, grace period, and refund/cancellation policy remain administrator-configurable and must be confirmed before accepting payments. Do not invent payment details or prices.

## User roles and access rules

1. Visitor — public homepage, product features, instrument coverage, subscription information, risk disclaimer, sign-in and registration.
2. Registered / pending — account exists but cannot view subscriber-only signals until payment is reviewed and subscription is activated.
3. Active subscriber — full chart workspace, indicator presets, signal feed, entry/stop/target plans, history, and Telegram preferences.
4. Expired / suspended subscriber — public pages and account/billing status only; all subscriber API routes deny access.
5. Administrator — review payment submissions, activate/extend/expire/suspend subscriptions, manage users, update subscription price and payment instructions, and view audit history.

Authorisation must be enforced on the server for every protected page and API route. Hiding UI elements or checking subscription status only in browser JavaScript is not sufficient. Never expose service-role keys, MT5 bridge tokens, Telegram bot tokens, or broker credentials to the browser.

## Public website pages

- Home / product overview
- Features and instrument coverage
- Scalping and holding analysis explanations
- Monthly subscription page (price and payment instructions populated only from administrator settings)
- Register, sign in, sign out, password recovery
- Terms, privacy, risk disclosure, contact/support

## Subscriber workspace

- Overview: feed health, latest signals, watchlist, subscription status, Telegram connection status.
- Instrument explorer: all seven supported instruments, searchable and filterable.
- Dedicated chart per instrument with symbol-specific precision and quote metadata supplied by the broker feed.
- Scalping workspace: M15 chart with H1 trend context.
- Holding workspace: M15 and H1 chart/signal analysis only; higher timeframes are not exposed.
- Indicator controls: show/hide, parameters, presets, and timeframe-specific configuration.
- Signal feed: BUY / SELL / WAIT / CANCELLED / INVALIDATED, with reason and timestamps.
- Signal detail: entry or entry zone, invalidation, stop loss, TP1/TP2/TP3, risk/reward, timeframe, indicator evidence, and status.
- Signal history and outcome tracking based on subsequent market prices; clearly distinguish simulated/theoretical outcomes from executed broker trades.
- Telegram preferences: connect/verify chat, select instruments and signal categories, test notification.

## Indicator presets

### Scalping (configurable, not represented as a guaranteed strategy)
- EMA 9, 21, 50; optional EMA 200 trend filter
- RSI 7 and RSI 14
- MACD (12, 26, 9)
- VWAP where reliable session/volume data exists
- Bollinger Bands (20, 2)
- ATR (14) for volatility-aware invalidation and target distance
- Support/resistance and previous session levels
- Spread and volatility filters; block signals when quote feed is stale or spread is abnormal

Primary chart timeframe: M15. Context: H1.

### Holding / swing analysis
- EMA 20, 50, 100, 200
- RSI 14
- MACD (12, 26, 9)
- ADX (14)
- ATR (14)
- Bollinger Bands (20, 2)
- Fibonacci retracement and support/resistance zones
- Higher-timeframe trend and breakout/retest context

Supported chart timeframes: M15 and H1 only.

Indicator values and strategy rules must be calculated from validated candle history. Do not fabricate indicators, signals, confidence percentages, prices, or chart candles. If required history is missing or stale, show WAIT / DATA UNAVAILABLE.

## Signal and risk-plan requirements

Every published setup must include:
- Instrument and direction
- Strategy type and analysis timeframe
- Signal creation time in UTC and local display time
- Entry price or entry zone; state whether the setup is pending or triggered
- Stop-loss / invalidation level and rationale
- TP1, TP2, TP3 where the setup supports multiple targets
- Risk in price units and reward/risk ratio for each target
- Spread/data-quality status and signal expiry / invalidation conditions
- Indicator evidence and concise rationale
- Lifecycle state: candidate, confirmed, triggered (market-price condition only), TP reached, stopped, cancelled, expired, or invalidated

A signal's "triggered" state means the market-price condition was observed by the signal monitor; it does not mean an order was executed. Never describe a signal as an actual trade or realised profit unless independently reconciled with broker position/deal data. In Phase 1, all performance results are theoretical/simulated and must be labelled accordingly.

Do not publish a setup if feed timestamps are stale, candles are incomplete, the spread exceeds a configurable threshold, or the calculated risk/target plan is invalid. Avoid duplicate alerts for the same signal; use stable signal IDs and lifecycle-state deduplication.

## Telegram notifications

- Subscriber must explicitly connect and verify their Telegram chat.
- Send only to verified subscriber chat IDs with an active subscription and enabled preferences.
- Notify on new confirmed signal, entry-condition observed, TP1/TP2/TP3 reached, stop/invalidation, cancellation, expiry, and material risk-plan update.
- Every message includes instrument, direction, strategy/timeframe, entry, SL, targets, risk/reward, UTC timestamp, and "SIGNAL ONLY — NO ORDER PLACED".
- Admin/system alerts are separate from subscriber trading alerts.
- Protect bot token on the server; never expose it in web JavaScript or public API responses.
- Include opt-out controls and delivery-failure logging.

## Manual monthly subscription workflow

1. Visitor creates account and verifies email.
2. User sees current monthly price, administrator-provided payment instructions, and a unique payment reference.
3. User submits payment reference and, if enabled by the administrator, proof of payment.
4. Subscription remains PENDING until an administrator verifies payment outside the platform.
5. Administrator approves or rejects with an audit reason.
6. Approval activates access for one calendar month from the configured activation timestamp; renewal requires another manual review/payment.
7. Expiry automatically removes subscriber API access and Telegram signal delivery. The user retains account access to renew.
8. Admin can suspend, revoke, or grant a documented extension; every action is audited.

Do not claim a payment was received merely because a user submitted a reference or uploaded proof.

## Market data and chart requirements

- Broker-specific XM MT5 data is the authoritative source for these XM symbols.
- Display bid/ask, spread, last update time, source, and connection freshness.
- Candles must be timezone-aware UTC and ordered; chart UI converts to the user's display timezone.
- Expose M15 and H1 as the only selectable chart and signal timeframes.
- D1 candles may be ingested internally for previous-day pivot calculations, but must not be offered as a selectable chart or signal timeframe.
- Current backend stores market data in process memory. Durable storage, retention, indexes, and restart recovery are required before production subscriber access.
- No synthetic/demo chart candles may be presented as live market data.
- If MT5 Windows PC or its network is offline, show feed disconnected and suppress fresh signals.

## Security, privacy, reliability

- Use a maintained authentication provider with server-side session validation and email verification.
- Store subscription state in a database with server-side role checks and row-level access controls where supported.
- Admin accounts require MFA where available.
- Rate-limit login, payment submissions, Telegram connection, and protected APIs.
- Validate all payment references and uploads; limit file type and size; store proof privately.
- Keep immutable audit records for subscription and admin changes.
- Keep secrets in server-side environment variables.
- Restrict CORS to the deployed website origin.
- Use HTTPS, secure/HttpOnly/SameSite cookies, CSRF protection for mutations, and secure password recovery.
- Provide privacy policy, terms, risk disclosure, retention/deletion process, and support contact.
- Do not promise returns or describe indicator signals as guaranteed/professional financial advice.

## Architecture and deployment

- Frontend: existing Next.js app in `web/`, deployed on Vercel with root directory `web`.
- API: existing FastAPI service in `backend/`; it must be deployed separately on an always-on host for live feed processing and Telegram monitoring. Vercel serverless functions are not a replacement for the persistent MT5/Telegram worker.
- Data: durable database for users/subscriptions/payment submissions/signals/candles/audit records. Select and configure the provider before implementing production auth.
- Feed: existing Windows MT5 read-only bridge, with secure token rotation and validated UTC timestamps.
- Telegram: backend worker sends verified subscriber alerts.
- Charts: use a maintained financial charting library; chart data and overlays come from backend APIs.
- Vercel environment variables must contain only required public site URL and server-side API/auth configuration. Never prefix secrets with NEXT_PUBLIC.

## Existing implementation gaps to resolve before launch

- Web foundation currently has no authentication, subscription workflow, chart library, or subscriber access enforcement.
- Backend has no user/subscription/payment database or protected subscriber endpoints.
- Backend chart and signal endpoints accept M15 and H1; D1 is accepted only as an internal candle feed for pivot calculations.
- Backend market data is in-memory and is lost on process restart.
- Existing Telegram bot is owner-oriented and currently has GOLD/BTC-specific preferences; it needs verified per-subscriber delivery and ten-instrument preferences.
- Existing API CORS currently allows all origins; production must restrict this.
- Existing backend strategy is a basic H1/M15 experimental setup and does not yet calculate full scalp/holding indicator suites or entry/SL/TP plans.
- No order execution endpoints are to be added in this phase.

## Acceptance criteria

- Public visitor can browse marketing pages but cannot retrieve subscriber chart/signal data.
- Pending, expired, and suspended users receive server-side 403/unauthorised responses for subscriber APIs.
- Only an admin can approve/reject manual payments and alter subscription dates.
- Approved monthly subscriber can access all seven instrument workspaces.
- Chart timeframe controls offer only M15 and H1, and show live data only when the feed supplies fresh, validated candles.
- Each signal shows entry/entry zone, SL, TP1–TP3 where applicable, risk/reward, rationale, timestamp, and lifecycle state.
- Telegram messages reach only verified, active subscribers who opted in; duplicate lifecycle messages are suppressed.
- Feed outage or stale data produces an explicit unavailable state and no new signal.
- No broker order placement, modification, or closing code is added or called.
- Tests cover authentication, subscription expiry, admin-only approval, feed staleness, signal calculations, Telegram access controls, and duplicate notifications.


## Fibonacci retracement and risk-plan implementation
- BUY measures a bullish impulse from swing low to swing high; SELL measures a bearish impulse from swing high to swing low.
- Retracements: 23.6%, 38.2%, 50%, 61.8%, 78.6%; default pullback entry zone is 50%-61.8%.
- Candidate extension targets: 127.2%, 161.8%, 200%. Stop is beyond the swing invalidation point with a 0.5 ATR(14) buffer.
- Valid plans report entry, SL, TP1-TP3 and separate reward/risk. No plan is published unless price is in the entry zone and all target rewards are directionally positive.
- Fibonacci is a confirmation filter, not a standalone signal. Missing history or invalid geometry returns WAIT.
- Strategy, candle and signal tables are RLS-protected. Until subscription entitlements are implemented, candle and signal rows are administrator-readable only.
- Informational analysis only; order execution remains disabled.


## Telegram channel alerts

- The Telegram notifier supports separate SCALPING and POSITIONAL alert switches plus a master strategy-alert switch. POSITIONAL is disabled by default until a distinct H4/D1 strategy is implemented.
- A signal alert is sent only when a signal first enters a confirmed status; WAIT, NO_TRADE and stale-feed states are not trade alerts.
- Each alert includes instrument, direction, mode, timeframe, entry, stop loss, TP1-TP3, per-target reward/risk, Fibonacci levels, confirmation reason, status and optional dashboard URL.
- Bot credentials, owner Telegram numeric ID and channel ID must be stored only as backend environment secrets. Never commit a real token or paste it into source control.
- Add the bot to the intended Telegram channel as an administrator with permission to post. The owner links the channel by posting /link in that channel while the bot is present; alternatively configure TELEGRAM_CHANNEL_ID in the backend secret store.
- Existing monitor logic currently generates only the M15/H1 scalping-style setup, explicitly tagged SCALPING. The notifier refuses to classify untagged signals as either mode. A separate H4/D1 positional strategy and validated candle feed must be implemented before positional alerts can truthfully be enabled.
- Successfully delivered signal-event fingerprints are stored in the Telegram worker's SQLite state database to suppress duplicate alerts across ordinary process restarts. The database must be on persistent storage in production; failed deliveries are not marked sent and can be retried.
- The Telegram process must run continuously with the API worker. In-memory signal snapshots reset on restart, so persistent signal IDs and notification deduplication are required before production use.
- Channel posting is not yet verified until valid Telegram secrets are configured and the bot is added to the channel.
