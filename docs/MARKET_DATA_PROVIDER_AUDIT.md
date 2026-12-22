# Market-data provider audit (read-only)

## Purpose

This is an isolated diagnostic for evaluating BiQuote as a possible external
market-data source for the existing XM Trade Bot charts. It does not change the
website, backend, Supabase schema, strategy, signals, MT5 bridge, or execution
settings.

## Run the audit

Requirements: Python 3.10+ (standard library only).

From the repository root:

```bash
python tools/market_data_coverage_check.py
```

Optional: skip the seven-pair major-FX sample:

```bash
python tools/market_data_coverage_check.py --skip-forex-sample
```

The script writes `market-data-coverage-report.json` in the current directory.
The report is local output and is not uploaded anywhere.

## What it checks

- Existing XM internal symbols and candidate provider names.
- Latest quote availability using the provider's strict non-stale quote option.
- Candle history for M1, M5, M15, M30, H1, H4 and D1.
- At least 60 closed candles per interval (the current forming candle is excluded).
- Quote freshness (maximum age 120 seconds at audit start).
- Candle freshness (maximum age is the greater of 5 minutes or 3 times the interval).
- Source candle ordering detection (newest-first or oldest-first), normalization to oldest-first, duplicate timestamps, basic OHLC consistency, and unusually large timestamp gaps. The currently forming candle is excluded from completed-candle checks.
- Every configured candidate alias is tested; the selected candidate ranks freshness/history but is not a confirmed XM contract mapping.
- A starter sample of major forex pairs: EURUSD, GBPUSD, USDJPY, USDCHF,
  AUDUSD, USDCAD and NZDUSD.

Candidate mappings are hypotheses only:
- GOLD -> XAUUSD
- SILVER -> XAGUSD
- BTCUSD -> BTCUSD
- ETHUSD -> ETHUSD
- GER40Cash -> DE30 / GER40 / DAX40
- US100Cash -> USTEC / US100 / NAS100
- US30Cash -> US30 / US30Cash / DJ30
- US500Cash -> US500 / US500Cash / SPX500
- NETH25Cash -> NETH25Cash / NETH25 / AEX25 / NL25 / AEX
- OILCash -> USOIL / WTI / XTIUSD

A name match or returned candle series does **not** prove the feed is equivalent
to the XM contract. Compare quote timestamps, bid/ask, spreads, session times,
contract definitions and price differences against XM before considering
strategy use. BiQuote documents OHLC bars as mid-price data; they are not XM
bid/ask execution prices.

## Current provider limitations to account for

The public API documentation currently lists these candle intervals:
M1, M5, M15, M30, H1, H4 and D1. It does not document M3, H2 or H8. Do not
silently synthesize those intervals until the source data and aggregation
method are validated.

The OHLC endpoint may return bars newest-first. The audit detects the returned order and sorts completed bars oldest-first before checking the latest timestamp, freshness, chronological integrity, and gaps. The currently forming bar (`isOpen=true`) is excluded from completed-candle calculations.

The provider documents rolling candle windows rather than an unlimited archive.
The strategy must verify that enough completed candles are available for each
indicator and timeframe; the script flags intervals with fewer than 60 closed
bars as unavailable for this test.

Freshness thresholds are conservative screening rules, not exchange-session calendars. Weekend closures, holidays, and instrument-specific trading sessions can create legitimate gaps; review gap counts in context rather than treating every gap as a defect.

The catalogue contains more instruments than are quoting live at any one time.
A market being closed or temporarily unquoted must be reported as unavailable
or stale, not as a valid live price.

## Safety and licensing

- This script makes public GET requests only.
- It does not access XM credentials, MT5, the Render backend, Supabase or order
  endpoints.
- It cannot place, modify or close trades.
- Do not enable automated execution based on this report.
- BiQuote's published terms allow data to be displayed and used inside a
  product, including derived analytics/signals, but prohibit reselling or
  redistributing its raw feed as a separate data service. Recheck current terms
  before launch because provider terms and limits can change.
- Keep XM as the execution-price authority. External feed prices must not be
  treated as guaranteed XM tradable prices.

## Exit criteria before integration

1. All ten current instruments have a verified provider symbol or a documented
   coverage gap.
2. Each required timeframe has sufficient closed candle history, acceptable
   freshness, valid OHLC structure, chronological timestamps, and reviewed gaps.
3. The provider's live bid/ask and mid-price differences are measured against
   XM during overlapping market sessions.
4. Session hours, holidays, spread behaviour and stale-feed handling are tested.
5. The user explicitly approves a separate implementation PR after the audit.
