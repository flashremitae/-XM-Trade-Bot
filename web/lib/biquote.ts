type Raw = Record<string, unknown>;

type Candle = {
  time_utc: string;
  open: number;
  high: number;
  low: number;
  close: number;
  is_open: boolean;
};

type Quote = { bid: number; ask: number; time_utc: string };

const BASE_URL = "https://biquote.io";
const QUOTE_MAX_AGE_SECONDS = 300;
const providerSymbols: Record<string, string> = {
  GOLD: "XAUUSD",
  SILVER: "XAGUSD",
  BTCUSD: "BTCUSD",
  ETHUSD: "ETHUSD",
  GER40Cash: "DE30",
  US100Cash: "USTEC",
  US30Cash: "US30",
};
const intervals: Record<string, { source: string; aggregate?: number; seconds: number }> = {
  M1: { source: "1m", seconds: 60 },
  M3: { source: "1m", aggregate: 3, seconds: 180 },
  M5: { source: "5m", seconds: 300 },
  M15: { source: "15m", seconds: 900 },
  M30: { source: "30m", seconds: 1800 },
  H1: { source: "1h", seconds: 3600 },
  H2: { source: "1h", aggregate: 2, seconds: 7200 },
  H4: { source: "4h", seconds: 14400 },
  H8: { source: "4h", aggregate: 2, seconds: 28800 },
  D1: { source: "1d", seconds: 86400 },
};
const limits: Record<string, number> = {
  "1m": 300, "5m": 288, "15m": 192, "30m": 192,
  "1h": 168, "4h": 180, "1d": 200,
};
const cache = new Map<string, { expires: number; value: Raw }>();

function isRecord(value: unknown): value is Raw {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

async function getJson(path: string, params: Record<string, string>, ttlMs: number): Promise<Raw> {
  const query = new URLSearchParams(params).toString();
  const url = `${BASE_URL}${path}${query ? `?${query}` : ""}`;
  const cached = cache.get(url);
  if (cached && cached.expires > Date.now()) return cached.value;

  const response = await fetch(url, {
    cache: "no-store",
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) throw new Error(`BiQuote returned HTTP ${response.status}`);
  const value: unknown = await response.json();
  if (!isRecord(value)) throw new Error("Unexpected BiQuote response");
  cache.set(url, { expires: Date.now() + ttlMs, value });
  return value;
}

function parseBar(raw: unknown): Candle | null {
  if (!isRecord(raw)) return null;
  const time = typeof raw.openTime === "string" ? Date.parse(raw.openTime) : NaN;
  const open = Number(raw.open);
  const high = Number(raw.high);
  const low = Number(raw.low);
  const close = Number(raw.close);
  if (!Number.isFinite(time) || ![open, high, low, close].every(Number.isFinite)) return null;
  if ([open, high, low, close].some((value) => value <= 0)) return null;
  if (high < Math.max(open, close, low) || low > Math.min(open, close, high)) return null;
  return {
    time_utc: new Date(time).toISOString(),
    open,
    high,
    low,
    close,
    is_open: raw.isOpen === true,
  };
}

async function fetchBars(symbol: string, interval: string): Promise<Candle[]> {
  const payload = await getJson(
    `/api/${encodeURIComponent(symbol)}/ohlc`,
    { interval, limit: String(limits[interval]) },
    interval === "1m" || interval === "5m" || interval === "15m" ? 5000 : 15000,
  );
  if (!Array.isArray(payload.bars)) throw new Error("BiQuote OHLC response has no bars array");
  const unique = new Map<number, Candle>();
  for (const raw of payload.bars) {
    const bar = parseBar(raw);
    if (bar) unique.set(Date.parse(bar.time_utc), bar);
  }
  return [...unique.entries()].sort((a, b) => a[0] - b[0]).map((entry) => entry[1]);
}

function aggregateBars(bars: Candle[], baseSeconds: number, factor: number): Candle[] {
  const targetSeconds = baseSeconds * factor;
  const groups = new Map<number, Candle[]>();
  for (const bar of bars) {
    if (bar.is_open) continue;
    const epoch = Math.floor(Date.parse(bar.time_utc) / 1000);
    const bucket = epoch - (epoch % targetSeconds);
    const group = groups.get(bucket) ?? [];
    group.push(bar);
    groups.set(bucket, group);
  }

  const result: Candle[] = [];
  for (const [bucket, group] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
    group.sort((a, b) => Date.parse(a.time_utc) - Date.parse(b.time_utc));
    const expected = Array.from({ length: factor }, (_, index) => bucket + baseSeconds * index);
    const actual = group.map((bar) => Math.floor(Date.parse(bar.time_utc) / 1000));
    if (actual.length !== expected.length || actual.some((value, index) => value !== expected[index])) continue;
    result.push({
      time_utc: new Date(bucket * 1000).toISOString(),
      open: group[0].open,
      high: Math.max(...group.map((bar) => bar.high)),
      low: Math.min(...group.map((bar) => bar.low)),
      close: group[group.length - 1].close,
      is_open: false,
    });
  }
  return result;
}

function ema(values: number[], period: number): number {
  if (values.length < period) return 0;
  const multiplier = 2 / (period + 1);
  let value = values.slice(0, period).reduce((sum, item) => sum + item, 0) / period;
  for (const item of values.slice(period)) value = item * multiplier + value * (1 - multiplier);
  return value;
}

function fibonacciRetracements(candles: Candle[], direction: "BUY" | "SELL"): Record<string, number> | null {
  if (candles.length < 30) return null;
  const window = candles.slice(-48);
  const ranges: number[] = [];
  for (let index = window.length - 14; index < window.length; index += 1) {
    const current = window[index];
    const previous = window[index - 1];
    ranges.push(Math.max(
      current.high - current.low,
      Math.abs(current.high - previous.close),
      Math.abs(current.low - previous.close),
    ));
  }
  const atr = ranges.reduce((sum, value) => sum + value, 0) / ranges.length;
  if (!Number.isFinite(atr) || atr <= 0) return null;

  let swingLow: number;
  let swingHigh: number;
  if (direction === "BUY") {
    let lowIndex = 0;
    for (let index = 1; index < window.length; index += 1) {
      if (window[index].low < window[lowIndex].low) lowIndex = index;
    }
    if (lowIndex >= window.length - 5) return null;
    let highIndex = lowIndex + 1;
    for (let index = lowIndex + 2; index < window.length; index += 1) {
      if (window[index].high > window[highIndex].high) highIndex = index;
    }
    swingLow = window[lowIndex].low;
    swingHigh = window[highIndex].high;
  } else {
    let highIndex = 0;
    for (let index = 1; index < window.length; index += 1) {
      if (window[index].high > window[highIndex].high) highIndex = index;
    }
    if (highIndex >= window.length - 5) return null;
    let lowIndex = highIndex + 1;
    for (let index = highIndex + 2; index < window.length; index += 1) {
      if (window[index].low < window[lowIndex].low) lowIndex = index;
    }
    swingHigh = window[highIndex].high;
    swingLow = window[lowIndex].low;
  }

  const impulse = swingHigh - swingLow;
  if (impulse < 3 * atr) return null;
  const ratios = [0.236, 0.382, 0.5, 0.618, 0.786];
  return Object.fromEntries(ratios.map((ratio) => [
    String(ratio),
    Number((direction === "BUY"
      ? swingHigh - impulse * ratio
      : swingLow + impulse * ratio).toFixed(8)),
  ]));
}

function floorPivots(daily: Candle[]): Record<string, number> | null {
  const closed = daily.filter((bar) => !bar.is_open);
  const prior = closed[closed.length - 1];
  if (!prior) return null;
  const { high, low, close } = prior;
  const pp = (high + low + close) / 3;
  return {
    PP: pp, R1: 2 * pp - low, S1: 2 * pp - high,
    R2: pp + (high - low), S2: pp - (high - low),
    R3: high + 2 * (pp - low), S3: low - 2 * (high - pp),
  };
}

async function fetchQuote(symbol: string): Promise<{ quote: Quote | null; fresh: boolean; age: number | null; marketState: string }> {
  try {
    const payload = await getJson(`/api/${encodeURIComponent(symbol)}`, {}, 5000);
    const stampValue = typeof payload.timestamp === "string" ? payload.timestamp : payload.lastQuoteAt;
    const stamp = typeof stampValue === "string" ? Date.parse(stampValue) : NaN;
    const reportedAge = Number(payload.quoteAgeSeconds);
    const age = Number.isFinite(reportedAge) ? reportedAge : Number.isFinite(stamp) ? (Date.now() - stamp) / 1000 : NaN;
    const bid = Number(payload.bid);
    const ask = Number(payload.ask);
    const fresh = Number.isFinite(age) && age >= -5 && age <= QUOTE_MAX_AGE_SECONDS
      && Number.isFinite(stamp) && Number.isFinite(bid) && Number.isFinite(ask) && bid > 0 && ask >= bid;
    return {
      quote: fresh ? { bid, ask, time_utc: new Date(stamp).toISOString() } : null,
      fresh,
      age: Number.isFinite(age) ? age : null,
      marketState: typeof payload.marketState === "string" ? payload.marketState : "unknown",
    };
  } catch {
    return { quote: null, fresh: false, age: null, marketState: "unknown" };
  }
}

export async function fetchBiQuoteChart(symbol: string, timeframe: string): Promise<Raw | null> {
  const providerSymbol = providerSymbols[symbol];
  const config = intervals[timeframe];
  if (!providerSymbol || !config) return null;

  try {
    const baseSeconds = limits[config.source] ? ({ "1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400 } as Record<string, number>)[config.source] : 0;
    const [baseBars, quoteData, dailyBars] = await Promise.all([
      fetchBars(providerSymbol, config.source),
      fetchQuote(providerSymbol),
      config.source === "1d" ? Promise.resolve<Candle[]>([]) : fetchBars(providerSymbol, "1d").catch(() => []),
    ]);
    const candles = config.aggregate ? aggregateBars(baseBars, baseSeconds, config.aggregate) : baseBars;
    if (candles.length < 2) return null;

    const latestAge = (Date.now() - Date.parse(candles[candles.length - 1].time_utc)) / 1000;
    const candleFresh = latestAge >= -60 && latestAge <= Math.max(300, config.seconds * 3);
    if (!candleFresh) return null;

    const daily = config.source === "1d" ? baseBars : dailyBars;
    const completed = candles.filter((bar) => !bar.is_open);
    const closes = completed.map((bar) => bar.close);
    const fast = ema(closes, 20);
    const slow = ema(closes, 50);
    const trend = closes.length >= 50 ? fast > slow ? "BULLISH" : fast < slow ? "BEARISH" : "NEUTRAL" : "UNKNOWN";
    const fibDirection = trend === "BULLISH" ? "BUY" : trend === "BEARISH" ? "SELL" : null;
    const retracements = fibDirection ? fibonacciRetracements(completed, fibDirection) : null;

    return {
      symbol,
      timeframe,
      status: quoteData.fresh ? "CONNECTED" : "PARTIAL_DATA",
      trend,
      candles: candles.slice(-300),
      quote: quoteData.quote,
      pivots: floorPivots(daily),
      fibonacci: retracements && fibDirection ? { direction: fibDirection, retracements } : null,
      source: "BiQuote reference feed (not XM broker feed)",
      provider_symbol: providerSymbol,
      market_state: quoteData.marketState,
      quote_age_seconds: quoteData.age,
      order_execution_enabled: false,
      signals_enabled_for_source: false,
    };
  } catch {
    return null;
  }
}
