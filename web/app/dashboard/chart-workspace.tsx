"use client";

import { useEffect, useMemo, useState } from "react";
import TradingViewChart from "./TradingViewChart";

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
        <TradingViewChart symbol={selected} timeframe={timeframe} expanded={chartExpanded} />
      </div>
      <div className="signalEmpty"><b>{signal?.status ?? (strategyLive ? "NO CONFIRMED SETUP" : "SIGNALS PAUSED")}</b><p>{signal ? `${signal.direction ?? "—"} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"} · RR ${(signal.risk_reward ?? []).join(" / ") || "—"}` : strategyLive ? "No confirmed setup is available for this instrument and timeframe." : "Fresh verified XM MT5 data is required before strategy signals and trade levels are shown."}</p></div>
      <div className="chartDisclosure">TradingView supplies the visible chart and may use a different broker or exchange price feed from XM MT5. Our signals are calculated separately from verified central XM MT5 data. Entry, SL and TP are shown below the chart rather than drawn over a potentially different price feed. Order execution remains disabled.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin ? "ADMIN ACCESS" : "APPROVED SUBSCRIBER"}</span></div>
  </div>;
}
