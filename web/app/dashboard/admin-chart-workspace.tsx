"use client";

import { useEffect, useMemo, useState } from "react";
import XmCandlestickChart from "./XmCandlestickChart";
import WorkspacePanels from "./WorkspacePanels";
import MarketDataDiagnostics from "./MarketDataDiagnostics";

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
type ChartData = {
  status: string; reason?: string; trend?: string; source?: string; market_state?: string; quote_age_seconds?: number; candles: unknown[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: {low:number;high:number}; stop_loss?:number; take_profits?:number[] } | null;
};
type Signal = { symbol: string; status: string; direction?: string; timeframe: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

export default function ChartWorkspace({ userEmail, isAdmin }: { userEmail: string; isAdmin: boolean }) {
  const [selected, setSelected] = useState("GOLD");
  const [timeframe, setTimeframe] = useState("M15");
  const [data, setData] = useState<ChartData | null>(null);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [signalsStatus, setSignalsStatus] = useState("CHECKING");
  const [signalsReason, setSignalsReason] = useState<string | undefined>();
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
        if (active) { setData(chart); setSignals(signalPayload?.signals ?? []); setSignalsStatus(signalPayload?.status ?? "UNAVAILABLE"); setSignalsReason(signalPayload?.reason); setUpdated(new Date().toISOString()); }
      } catch {
        if (active) { setData({ status: "DATA_UNAVAILABLE", reason: "XM market-data service is unavailable.", candles: [] }); setSignalsStatus("UNAVAILABLE"); setSignalsReason("Could not load the protected signal feed."); }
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
      <div className="sidebarNote">The visible chart uses completed candles received from the central XM MT5 bridge. External reference feeds are not substituted.</div>
    </aside>
    <section className="chartMain">
      <div className="chartHeader"><div><div className="eyebrow">AUTOMATED TRADE SETUPS</div><h1>{market.symbol} <span>· {market.name}</span></h1></div><div className="xmMarketPrice">{current?<>XM MT5 · Bid {current.bid} / Ask {current.ask}</>: "XM MT5 QUOTE UNAVAILABLE"}</div></div>
      <div className="timeframeBar" aria-label="Chart timeframe">{timeframes.map(frame=><button key={frame.value} className={timeframe===frame.value?"chosen":""} onClick={()=>setTimeframe(frame.value)}>{frame.label}</button>)}</div>
      <div className={chartExpanded ? "xmChartFrame isExpanded" : "xmChartFrame"}>
        <div className="xmChartMeta"><span>{data?.status==="REFERENCE_ONLY" || data?.source?.startsWith("BiQuote") ? "REFERENCE DATA · STRATEGY PAUSED" : data?.status==="HISTORICAL_DATA" ? "XM MT5 STORED HISTORY · NOT LIVE" : data?.status==="CONNECTED"?"XM MT5 LIVE FEED":data?.status==="PARTIAL_DATA"?"XM CANDLES AVAILABLE · LIVE QUOTE UNAVAILABLE":"MARKET DATA UNAVAILABLE"}</span><span className="xmChartMetaActions"><span>{data?.trend??"TREND UNKNOWN"}</span><button type="button" onClick={()=>setChartExpanded(value=>!value)} aria-label={chartExpanded?"Close expanded chart":"Expand chart"}>{chartExpanded?"Close chart ✕":"Expand chart ⛶"}</button></span></div>
        <XmCandlestickChart data={data} signal={signal} expanded={chartExpanded}/>
      </div>
      <WorkspacePanels symbol={selected} timeframe={timeframe} chart={data} signals={signals} signalsStatus={signalsStatus} signalsReason={signalsReason} />
      <MarketDataDiagnostics />
      <div className="chartDisclosure">Visible candles, EMA20, EMA50 and RSI14 are calculated from completed XM MT5 bridge candles. Fibonacci, daily pivots and trade levels are drawn only when verified data is available. Stored history is labelled separately from live data. Order execution remains disabled.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
