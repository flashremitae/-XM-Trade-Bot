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
  status: string; reason?: string; trend?: string; source?: string; market_state?: string; quote_age_seconds?: number; candles: Candle[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: {low:number;high:number}; stop_loss?:number; take_profits?:number[] } | null;
};
type Signal = { symbol: string; status: string; trend?: string; direction?: string; timeframe?: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

function PriceChart({ data, signal }: { data: ChartData | null; signal?: Signal }) {
  const width = 1100, height = 470, left = 14, right = 110, top = 18, bottom = 28;
  const candles = data?.candles ?? [];
  if (!candles.length) return <div className="xmChartEmpty">{data?.reason ?? "Waiting for verified market-data candles for this timeframe."}</div>;
  const visible = candles.slice(-110);
  const levels = [
    ...Object.entries(data?.pivots ?? {}).map(([name, price]) => ({ name, price, kind: "pivot" })),
    ...Object.entries(data?.fibonacci?.retracements ?? {}).map(([ratio, price]) => ({ name: `FIB ${ratio}`, price, kind: "fib" })),
    ...(signal?.status?.startsWith("CONFIRMED") && signal.entry ? [
      { name: "ENTRY", price: signal.entry, kind: "trade" },
      ...(signal.stop_loss ? [{ name: "SL", price: signal.stop_loss, kind: "trade" }] : []),
      ...(signal.take_profits ?? []).map((price, i) => ({ name: `TP${i+1}`, price, kind: "trade" })),
    ] : []),
  ];
  const min = Math.min(...visible.map(c => c.low), ...levels.map(l => l.price));
  const max = Math.max(...visible.map(c => c.high), ...levels.map(l => l.price));
  const pad = (max-min)*0.08 || max*0.001;
  const lo = min-pad, hi=max+pad;
  const x = (i:number) => left + i*(width-left-right)/Math.max(1,visible.length-1);
  const y = (v:number) => top+(hi-v)*(height-top-bottom)/(hi-lo);
  const bodyW = Math.max(2, Math.min(8, (width-left-right)/visible.length*0.62));
  return <div className="xmChartScroll"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Market-data candlestick chart with automatic reference overlays">
    {[0,1,2,3,4].map(i => { const value=hi-(hi-lo)*i/4; return <g key={i}><line x1={left} x2={width-right+4} y1={y(value)} y2={y(value)} stroke="#24344d" strokeDasharray="3 5"/><text x={width-right+10} y={y(value)+4} fill="#9eacc0" fontSize="12">{value.toFixed(2)}</text></g>; })}
    {visible.map((c,i) => {const rising=c.close>=c.open;const xx=x(i);return <g key={c.time_utc}><line x1={xx} x2={xx} y1={y(c.high)} y2={y(c.low)} stroke={rising?"#24c78a":"#f16b76"} strokeWidth="1.5"/><rect x={xx-bodyW/2} y={Math.min(y(c.open),y(c.close))} width={bodyW} height={Math.max(1,Math.abs(y(c.open)-y(c.close)))} fill={rising?"#24c78a":"#f16b76"}/></g>;})}
    {levels.map((l,i)=><g key={l.name}><line x1={left} x2={width-right+4} y1={y(l.price)} y2={y(l.price)} stroke={l.kind==="trade"?"#f5b94c":l.kind==="fib"?"#9a8cff":"#6c91ad"} strokeWidth={l.kind==="trade"?2:1} strokeDasharray={l.kind==="pivot"?"2 5":"6 4"}/><text x={width-right+10} y={y(l.price)+4} fill={l.kind==="trade"?"#f5b94c":l.kind==="fib"?"#b9aaff":"#9dbbd0"} fontSize="11">{l.name}</text></g>)}
  </svg></div>;
}

export default function ChartWorkspace({ userEmail, isAdmin }: { userEmail: string; isAdmin: boolean }) {
  const [selected, setSelected] = useState("GOLD");
  const [timeframe, setTimeframe] = useState("M15");
  const [data, setData] = useState<ChartData | null>(null);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [updated, setUpdated] = useState<string | null>(null);
  const market = useMemo(() => instruments.find(item => item.symbol === selected) ?? instruments[0], [selected]);
  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [chartResponse, signalResponse] = await Promise.all([
          fetch(`/api/market-chart/${encodeURIComponent(selected)}?timeframe=${timeframe}`, { cache: "no-store" }),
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
  const signal = signals.find(item => item.symbol === selected && item.timeframe === timeframe);
  const current = data?.quote;
  const trendFrames = [{label:"M15",value:"M15"},{label:"M30",value:"M30"},{label:"H1",value:"H1"},{label:"H4",value:"H4"},{label:"D1",value:"D1"}].map(frame => ({...frame, signal: signals.find(item => item.symbol === selected && item.timeframe === frame.value)}));
  const level = (value?: number) => value == null ? "—" : value.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:5});
  return <div className="workspace">
    <aside className="workspaceSidebar">
      <div className="sidebarCaption">INSTRUMENTS</div>
      {instruments.map(item => <button key={item.symbol} className={selected===item.symbol?"marketChoice active":"marketChoice"} onClick={()=>setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
      <div className="sidebarNote">XM MT5 is preferred when connected. BiQuote is a clearly labelled chart-only reference fallback when your PC is off; it never feeds XM signals or trade execution.</div>
    </aside>
    <section className="chartMain">
      <div className="chartHeader"><div><div className="eyebrow">AUTOMATED TRADE SETUPS</div><h1>{market.symbol} <span>· {market.name}</span></h1></div><div className="xmMarketPrice">{current?<>Bid {current.bid} / Ask {current.ask}</>: "LIVE PRICE UNAVAILABLE"}</div></div>
      <div className="timeframeBar" aria-label="Chart timeframe">{timeframes.map(frame=><button key={frame.value} className={timeframe===frame.value?"chosen":""} onClick={()=>setTimeframe(frame.value)}>{frame.label}</button>)}</div>
      <div className="xmChartFrame">
        <div className="xmChartMeta"><span>{data?.source?.startsWith("BiQuote") ? "BIQUOTE LIVE REFERENCE FEED · NOT XM" : data?.status==="CONNECTED"?"XM MT5 LIVE FEED":data?.status==="PARTIAL_DATA"?"XM CANDLES AVAILABLE · LIVE QUOTE UNAVAILABLE":"MARKET DATA UNAVAILABLE"}</span><span>{data?.trend??"TREND UNKNOWN"}</span></div>
        <PriceChart data={data} signal={signal}/>
      </div>
      <div className="xmOverlayLegend"><span>— Standard pivot levels</span><span>– – Automatic Fibonacci</span><span>— Entry / SL / TP</span></div>
      <section className="trendPanel"><div className="trendPanelHeading"><b>MULTI-TIMEFRAME TREND</b><small>Based on verified closed XM MT5 candles</small></div><div className="trendGrid">{trendFrames.map(frame => <div className="trendCell" key={frame.value}><b>{frame.label}</b><strong className={frame.signal?.trend === "BULLISH" ? "trendBull" : frame.signal?.trend === "BEARISH" ? "trendBear" : "trendNeutral"}>{frame.signal?.trend ?? "UNKNOWN"}</strong><small>{frame.signal?.status ?? "WAITING FOR DATA"}</small></div>)}</div></section>
      <section className="tradeLevels"><div className="trendPanelHeading"><b>TRADE LEVELS</b><small>Signal plan · not an executed trade</small></div><div className="tradeLevelGrid"><div><small>ENTRY</small><b>{level(signal?.entry)}</b></div><div><small>STOP LOSS</small><b className="trendBear">{level(signal?.stop_loss)}</b></div><div><small>TAKE PROFIT 1</small><b className="trendBull">{level(signal?.take_profits?.[0])}</b></div><div><small>TAKE PROFIT 2</small><b className="trendBull">{level(signal?.take_profits?.[1])}</b></div><div><small>TAKE PROFIT 3</small><b className="trendBull">{level(signal?.take_profits?.[2])}</b></div><div><small>ACTUAL EXIT</small><b>—</b></div></div><p>Actual exit price and time will appear only after a broker-confirmed position close is recorded.</p></section>
      <div className="signalEmpty"><span className="amberDot"/> {signal?.status ?? "WAITING FOR VERIFIED SETUP"}<p>{signal ? `${signal.direction} · ${signal.timeframe} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"}` : "No confirmed setup is available for this instrument and timeframe. The chart will not invent trade levels."}</p></div>
      <div className="chartDisclosure">XM MT5 is the primary source when connected. If your PC is off or XM candles are stale, chart display can use the separately labelled BiQuote reference feed. BiQuote prices are not XM prices and are never used for XM trade signals or order execution. Stale or unavailable data is not presented as live.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
