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
  status: string; reason?: string; trend?: string; source?: string; market_state?: string; quote_age_seconds?: number; candles: Candle[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: {low:number;high:number}; stop_loss?:number; take_profits?:number[] } | null;
};
type Signal = { symbol: string; status: string; direction?: string; timeframe?: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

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
        const [chartResponse, signalResponse] = await Promise.all([
          fetch(`/api/market-chart/${encodeURIComponent(selected)}?timeframe=${timeframe}&history=1`, { cache: "no-store" }),
          fetch("/api/signals", { cache: "no-store" }).catch(() => null),
        ]);
        const chart = await chartResponse.json();
        const signalPayload = signalResponse?.ok ? await signalResponse.json() : null;
        if (active) { setData(chart); setSignals(signalPayload?.signals ?? []); setUpdated(new Date().toISOString()); }
      } catch {
        if (active) setData({ status: "DATA_UNAVAILABLE", reason: "XM market-data service is unavailable.", candles: [] });
      }
    };
    void load();
    const timer = window.setInterval(load, 10000);
    return () => { active = false; window.clearInterval(timer); };
  }, [selected, timeframe]);
  const signal = data?.status === "CONNECTED" && !data?.source?.startsWith("BiQuote") ? signals.find(item => item.symbol === selected && item.timeframe === timeframe) : undefined;
  const current = data?.quote;
  return <div className="workspace">
    <aside className="workspaceSidebar">
      <div className="sidebarCaption">INSTRUMENTS</div>
      {instruments.map(item => <button key={item.symbol} className={selected===item.symbol?"marketChoice active":"marketChoice"} onClick={()=>setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
      <div className="sidebarNote">XM MT5 is preferred when connected. BiQuote is a clearly labelled chart-only reference fallback when your PC is off; it never feeds XM signals or trade execution.</div>
    </aside>
    <section className="chartMain">
      <div className="chartHeader"><div><div className="eyebrow">AUTOMATED TRADE SETUPS</div><h1>{market.symbol} <span>· {market.name}</span></h1></div><div className="xmMarketPrice">{current?<>Bid {current.bid} / Ask {current.ask}</>: "LIVE PRICE UNAVAILABLE"}</div></div>
      <div className="timeframeBar" aria-label="Chart timeframe">{timeframes.map(frame=><button key={frame.value} className={timeframe===frame.value?"chosen":""} onClick={()=>setTimeframe(frame.value)}>{frame.label}</button>)}</div>
      <div className={chartExpanded ? "xmChartFrame isExpanded" : "xmChartFrame"}>
        <div className="xmChartMeta"><span>{data?.status==="REFERENCE_ONLY" || data?.source?.startsWith("BiQuote") ? "REFERENCE DATA · STRATEGY PAUSED" : data?.status==="HISTORICAL_DATA" ? "STORED XM MT5 HISTORY · NOT LIVE" : data?.status==="CONNECTED"?"XM MT5 LIVE FEED":data?.status==="PARTIAL_DATA"?"XM CANDLES AVAILABLE · LIVE QUOTE UNAVAILABLE":"MARKET DATA UNAVAILABLE"}</span><span className="xmChartMetaActions"><span>{data?.trend??"TREND UNKNOWN"}</span><button type="button" onClick={()=>setChartExpanded(value=>!value)} aria-label={chartExpanded?"Close expanded chart":"Expand chart"}>{chartExpanded?"Close chart ✕":"Expand chart ⛶"}</button></span></div>
        <TradingViewChart symbol={selected} timeframe={timeframe} expanded={chartExpanded}/>
      </div>
      
      <div className="signalEmpty"><span className="amberDot"/> {signal?.status ?? (data?.source?.startsWith("BiQuote") ? "REFERENCE CHART · XM SIGNALS NOT AVAILABLE" : "WAITING FOR VERIFIED SETUP")}<p>{signal ? `${signal.direction} · ${signal.timeframe} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"}` : data?.source?.startsWith("BiQuote") ? "BiQuote is used for chart display only. Trade signals require fresh XM MT5 data." : "No confirmed setup is available for this instrument and timeframe. The chart will not invent trade levels."}</p></div>
      {data?.status === "HISTORICAL_DATA" && <div className="signalEmpty">HISTORICAL DATA · NOT LIVE<p>These candles are restored from stored XM MT5 history. Trend, Fibonacci and pivot calculations are based on this historical dataset; do not treat them as current market conditions.</p></div>}
      <div className="chartDisclosure">TradingView supplies the visible chart and may use a different broker or exchange price feed from XM MT5. Admin strategy levels and signals below are calculated separately from verified central XM MT5 data; they are not drawn over TradingView candles because the price feeds may differ. Stored XM MT5 history remains separately labelled and is not represented as TradingView history. Order execution remains disabled.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
