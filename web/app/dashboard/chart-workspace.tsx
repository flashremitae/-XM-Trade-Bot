"use client";

import { useEffect, useMemo, useState } from "react";

const instruments = [
  { symbol: "GOLD", name: "Gold" }, { symbol: "SILVER", name: "Silver" },
  { symbol: "BTCUSD", name: "Bitcoin / USD" }, { symbol: "ETHUSD", name: "Ethereum / USD" },
  { symbol: "GER40Cash", name: "Germany 40" }, { symbol: "US100Cash", name: "US 100" },
  { symbol: "US30Cash", name: "Wall Street 30" },
];
const timeframes = [
  { label: "1m", value: "M1" }, { label: "3m", value: "M3" }, { label: "5m", value: "M5" },
  { label: "15m", value: "M15" }, { label: "30m", value: "M30" }, { label: "1H", value: "H1" },
  { label: "2H", value: "H2" }, { label: "4H", value: "H4" }, { label: "8H", value: "H8" },
  { label: "1D", value: "D1" },
];
type Candle = { time_utc: string; open: number; high: number; low: number; close: number };
type ChartData = {
  status: string;
  reason?: string;
  source?: string;
  market_state?: string;
  quote_age_seconds?: number;
  candles: Candle[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  trend?: string;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number> } | null;
};
type Signal = { symbol: string; timeframe: string; status: string; direction?: string; entry?: number | null; stop_loss?: number | null; take_profits?: number[]; risk_reward?: number[] };

function formatTime(value: string, timeframe: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, timeframe === "D1"
    ? { year: "numeric", month: "short", day: "2-digit" }
    : { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(date);
}

function PriceChart({ data, signal, timeframe, expanded }: { data: ChartData | null; signal?: Signal; timeframe: string; expanded: boolean }) {
  const [zoom, setZoom] = useState(1);
  const [selectedTime, setSelectedTime] = useState<string | null>(null);
  const candles = data?.candles ?? [];
  const count = Math.max(25, Math.min(candles.length, Math.round(150 / zoom)));
  const visible = candles.slice(-count);
  const selected = visible.find(c => c.time_utc === selectedTime) ?? visible[visible.length - 1];
  const width = Math.max(420, 1100 * zoom);
  const height = expanded ? 720 : 470;
  const left = 20, right = 92, top = 24, bottom = 42, plotRight = width - right;
  if (!candles.length) return <div className="xmChartEmpty">{data?.reason ?? "Waiting for market-data candles for this timeframe."}</div>;
  const liveStrategy = data?.status === "CONNECTED" && !data?.source?.startsWith("BiQuote");
  const pivots = liveStrategy ? Object.entries(data?.pivots ?? {}).map(([name, price]) => ({ name, price })) : [];
  const fibs = liveStrategy ? Object.entries(data?.fibonacci?.retracements ?? {}).map(([ratio, price]) => ({ name: `FIB ${ratio}`, price, ratio })) : [];
  const trades = liveStrategy && signal?.status?.startsWith("CONFIRMED") ? [
    ...(signal.entry ? [{ name: "ENTRY", price: signal.entry }] : []),
    ...(signal.stop_loss ? [{ name: "SL", price: signal.stop_loss }] : []),
    ...(signal.take_profits ?? []).map((price, index) => ({ name: `TP${index + 1}`, price })),
  ] : [];
  const scaleLevels = [...pivots, ...trades];
  const min = Math.min(...visible.map(c => c.low), ...scaleLevels.map(level => level.price));
  const max = Math.max(...visible.map(c => c.high), ...scaleLevels.map(level => level.price));
  const pad = (max - min) * 0.08 || Math.max(Math.abs(max) * 0.001, 0.01);
  const lo = min - pad, hi = max + pad;
  const x = (i: number) => left + i * (plotRight - left) / Math.max(1, visible.length - 1);
  const y = (v: number) => top + (hi - v) * (height - top - bottom) / (hi - lo);
  const candleW = Math.max(2, Math.min(18, (plotRight - left) / Math.max(visible.length, 1) * 0.64));
  const selectedIndex = selected ? visible.findIndex(c => c.time_utc === selected.time_utc) : -1;
  const priceFormat = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 5 });
  return (
    <div className="xmPriceChartBody">
      <div className="xmChartToolbar">
        <div className="xmOHLC">
          <b>{selected ? formatTime(selected.time_utc, timeframe) : "No candle selected"}</b>
          {selected && <><span>O <strong>{priceFormat(selected.open)}</strong></span><span>H <strong>{priceFormat(selected.high)}</strong></span><span>L <strong>{priceFormat(selected.low)}</strong></span><span>C <strong>{priceFormat(selected.close)}</strong></span><span className={selected.close >= selected.open ? "positive" : "negative"}>{selected.close >= selected.open ? "+" : ""}{priceFormat(selected.close - selected.open)}</span></>}
        </div>
        <div className="xmZoomControls">
          <button type="button" onClick={() => setZoom(v => Math.max(0.5, Number((v - 0.25).toFixed(2))))} disabled={zoom <= 0.5} aria-label="Zoom out">−</button>
          <span>{Math.round(zoom * 100)}%</span>
          <button type="button" onClick={() => setZoom(v => Math.min(3, Number((v + 0.25).toFixed(2))))} disabled={zoom >= 3} aria-label="Zoom in">+</button>
          <button type="button" onClick={() => setZoom(1)}>Reset</button>
        </div>
      </div>
      <div className="xmChartScroll" aria-label="Scrollable candlestick chart. Select a candle to inspect OHLC values.">
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Price-only candlestick chart">
          <rect width={width} height={height} fill="#ffffff" />
          {[0, 1, 2, 3, 4].map(i => {
            const value = hi - (hi - lo) * i / 4;
            return <g key={i}><line x1={left} x2={plotRight} y1={y(value)} y2={y(value)} stroke="#e2e8f0" strokeDasharray="3 5" /><text x={plotRight + 8} y={y(value) + 4} fill="#475569" fontSize="12">{priceFormat(value)}</text></g>;
          })}
          {visible.map((c, i) => {
            const rising = c.close >= c.open, xx = x(i), chosen = i === selectedIndex;
            const color = rising ? "#159b69" : "#dc4b58";
            const bodyTop = Math.min(y(c.open), y(c.close));
            const bodyHeight = Math.max(1.5, Math.abs(y(c.open) - y(c.close)));
            return <g key={c.time_utc} onClick={() => setSelectedTime(c.time_utc)} onMouseEnter={() => setSelectedTime(c.time_utc)} style={{ cursor: "crosshair" }}>
              {chosen && <rect x={xx - candleW * 0.9} y={top} width={candleW * 1.8} height={height - top - bottom} fill="#dbeafe" opacity=".42" />}
              <line x1={xx} x2={xx} y1={y(c.high)} y2={y(c.low)} stroke={color} strokeWidth={1.5} />
              <rect x={xx - candleW / 2} y={bodyTop} width={candleW} height={bodyHeight} fill={color} stroke={color} />
            </g>;
          })}
          {pivots.map(level => <g key={level.name}><line x1={left} x2={plotRight} y1={y(level.price)} y2={y(level.price)} stroke="#64748b" strokeDasharray="2 5" /><text x={plotRight + 8} y={y(level.price) + 4} fill="#475569" fontSize="10">{level.name}</text></g>)}
          {fibs.map(level => <g key={level.name}><line x1={left} x2={plotRight} y1={y(level.price)} y2={y(level.price)} stroke="#8b5cf6" strokeDasharray="7 4" strokeWidth="1.5" /><text x={plotRight + 8} y={y(level.price) + 4} fill="#6d28d9" fontSize="10">{level.name}</text></g>)}
          {trades.map(level => <g key={level.name}><line x1={left} x2={plotRight} y1={y(level.price)} y2={y(level.price)} stroke="#b7791f" strokeDasharray="7 3" strokeWidth="2" /><text x={plotRight + 8} y={y(level.price) + 4} fill="#94600f" fontSize="10" fontWeight="700">{level.name}</text></g>)}
          {selected && selectedIndex >= 0 && <line x1={x(selectedIndex)} x2={x(selectedIndex)} y1={top} y2={height - bottom} stroke="#64748b" strokeDasharray="4 4" />}
          <text x={left} y={height - 12} fill="#64748b" fontSize="11">{visible[0] ? formatTime(visible[0].time_utc, timeframe) : ""}</text>
          <text x={plotRight} y={height - 12} fill="#64748b" fontSize="11" textAnchor="end">{visible[visible.length - 1] ? formatTime(visible[visible.length - 1].time_utc, timeframe) : ""}</text>
        </svg>
      </div>
      <div className="xmChartHint">Move across candles to inspect OHLC · Scroll horizontally to browse history · Use + / − to zoom</div>
    </div>
  );
}

export default function ChartWorkspace({ userEmail, isAdmin }: { userEmail: string; isAdmin: boolean }) {
  const [selected, setSelected] = useState("GOLD");
  const [timeframe, setTimeframe] = useState("M15");
  const [data, setData] = useState<ChartData | null>(null);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [updated, setUpdated] = useState<string | null>(null);
  const [chartExpanded, setChartExpanded] = useState(false);
  const market = useMemo(() => instruments.find(item => item.symbol === selected) ?? instruments[0], [selected]);
  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [response, signalResponse] = await Promise.all([
          fetch(`/api/market-chart/${encodeURIComponent(selected)}?timeframe=${timeframe}`, { cache: "no-store" }),
          fetch("/api/signals", { cache: "no-store" }).catch(() => null),
        ]);
        const chart = await response.json();
        const signalPayload = signalResponse?.ok ? await signalResponse.json() : null;
        if (active) { setData(chart); setSignals(signalPayload?.signals ?? []); setUpdated(new Date().toISOString()); }
      } catch {
        if (active) setData({ status: "DATA_UNAVAILABLE", reason: "Market-data service is unavailable.", candles: [] });
      }
    };
    void load();
    const timer = window.setInterval(load, 10000);
    return () => { active = false; window.clearInterval(timer); };
  }, [selected, timeframe]);
  useEffect(() => {
    if (!chartExpanded) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setChartExpanded(false); };
    window.addEventListener("keydown", closeOnEscape);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", closeOnEscape); document.body.style.overflow = ""; };
  }, [chartExpanded]);
  const current = data?.quote;
  const strategyLive = data?.status === "CONNECTED" && !data?.source?.startsWith("BiQuote");
  const signal = strategyLive ? signals.find(item => item.symbol === selected && item.timeframe === timeframe) : undefined;
  const sourceLabel = data?.status === "REFERENCE_ONLY" || data?.source?.startsWith("BiQuote")
    ? "REFERENCE PRICE DATA · STRATEGY PAUSED"
    : data?.status === "CONNECTED" ? "XM MT5 LIVE DATA · VERIFIED STRATEGY ACTIVE"
    : data?.status === "PARTIAL_DATA" ? "XM MT5 CANDLES · LIVE QUOTE UNAVAILABLE"
    : "MARKET DATA UNAVAILABLE";
  return <div className="workspace">
    <aside className="workspaceSidebar">
      <div className="sidebarCaption">INSTRUMENTS</div>
      {instruments.map(item => <button key={item.symbol} className={selected === item.symbol ? "marketChoice active" : "marketChoice"} onClick={() => setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
      <div className="sidebarNote">Chart access requires an approved, active subscription or administrator access. Reference-feed prices are labelled separately from XM MT5 data.</div>
    </aside>
    <section className="chartMain">
      <div className="chartHeader"><div><div className="eyebrow">PRICE CHART</div><h1>{market.symbol} <span>· {market.name}</span></h1></div><div className="xmMarketPrice">{current ? `Bid ${current.bid} / Ask ${current.ask}` : "LIVE QUOTE UNAVAILABLE"}</div></div>
      <div className="timeframeBar" aria-label="Chart timeframe">{timeframes.map(frame => <button key={frame.value} className={timeframe === frame.value ? "chosen" : ""} onClick={() => setTimeframe(frame.value)}>{frame.label}</button>)}</div>
      <div className={chartExpanded ? "xmChartFrame isExpanded" : "xmChartFrame"}>
        <div className="xmChartMeta"><span>{sourceLabel}</span><span className="xmChartMetaActions"><span>{timeframe}</span><button type="button" onClick={() => setChartExpanded(value => !value)} aria-label={chartExpanded ? "Close expanded chart" : "Expand chart"}>{chartExpanded ? "Close chart ✕" : "Expand chart ⛶"}</button></span></div>
        <PriceChart data={data} signal={signal} timeframe={timeframe} expanded={chartExpanded} />
      </div>
      <div className="chartDisclosure">{strategyLive ? `Verified central XM MT5 feed is connected. Trend (${data?.trend ?? "UNKNOWN"}), Fibonacci and pivot overlays are active where data is available. ${signal ? `Signal: ${signal.status} · ${signal.direction ?? "—"} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"}.` : "No confirmed trade setup is available for this timeframe."}` : "Central XM MT5 feed is disconnected or stale. Strategy indicators, signals, entry, stop-loss and take-profit levels are hidden. Reference candles, when available, are for chart display only and are not used to generate signals."}</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin ? "ADMIN ACCESS" : "APPROVED SUBSCRIBER"}</span></div>
  </div>;
}
