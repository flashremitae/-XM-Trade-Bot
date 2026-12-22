"use client";

import { useEffect, useMemo, useState } from "react";

const instruments = [
  { symbol: "GOLD", name: "Gold" }, { symbol: "SILVER", name: "Silver" },
  { symbol: "BTCUSD", name: "Bitcoin / USD" }, { symbol: "ETHUSD", name: "Ethereum / USD" },
  { symbol: "GER40Cash", name: "Germany 40" }, { symbol: "US100Cash", name: "US 100" },
  { symbol: "US30Cash", name: "Wall Street 30" },
];
const timeframes = [
  { label: "15m", value: "M15" },
  { label: "1H", value: "H1" },
];
type Candle = { time_utc: string; open: number; high: number; low: number; close: number };
type ChartData = {
  status: string; reason?: string; trend?: string; candles: Candle[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: {low:number;high:number}; stop_loss?:number; take_profits?:number[] } | null;
};
type Signal = { symbol: string; status: string; direction?: string; timeframe?: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

function PriceChart({ data, signal }: { data: ChartData | null; signal?: Signal }) {
  const width = 1100, height = 520, left = 18, right = 190, top = 24, bottom = 54;
  const candles = data?.candles ?? [];
  if (!candles.length) return <div className="xmChartEmpty">{data?.reason ?? "Waiting for verified XM MT5 candles for this timeframe."}</div>;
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
  const bodyW = Math.max(3, Math.min(9, (width-left-right)/visible.length*0.68));
  const labelPositions = levels.map((level, index) => ({ index, y: y(level.price) })).sort((a,b) => a.y-b.y);
  let previousLabelY = top - 16;
  for (const label of labelPositions) { label.y = Math.max(label.y, previousLabelY + 16); previousLabelY = label.y; }
  const labelYByIndex = new Map(labelPositions.map(item => [item.index, item.y]));
  const timeTicks = [0, Math.floor((visible.length-1)/4), Math.floor((visible.length-1)/2), Math.floor(3*(visible.length-1)/4), visible.length-1];
  const formatTime = (value:string) => { const date = new Date(value); return Number.isNaN(date.getTime()) ? "" : date.toLocaleString([], { month:"short", day:"numeric", hour:"2-digit", minute:"2-digit" }); };
  return <div className="xmChartScroll"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Verified XM MT5 candlestick chart with price scale, time axis and separated trade overlays">
    <text x={left} y={14} fill="#a9bdd4" fontSize="11" fontWeight="700">PRICE (XM MT5)</text>
    {[0,1,2,3,4].map(i => { const value=hi-(hi-lo)*i/4; return <g key={i}><line x1={left} x2={width-right+4} y1={y(value)} y2={y(value)} stroke="#30445e" strokeDasharray="3 5"/><text x={width-right+10} y={y(value)+4} fill="#d0dced" fontSize="13" fontWeight="600">{value.toFixed(2)}</text></g>; })}
    {visible.map((c,i) => {const rising=c.close>=c.open;const xx=x(i);return <g key={c.time_utc}><line x1={xx} x2={xx} y1={y(c.high)} y2={y(c.low)} stroke={rising?"#24c78a":"#f16b76"} strokeWidth="1.5"/><rect x={xx-bodyW/2} y={Math.min(y(c.open),y(c.close))} width={bodyW} height={Math.max(1,Math.abs(y(c.open)-y(c.close)))} fill={rising?"#24c78a":"#f16b76"}/></g>;})}
    {levels.map((l,i)=><g key={l.name}><line x1={left} x2={width-right+4} y1={y(l.price)} y2={y(l.price)} stroke={l.kind==="trade"?"#f5b94c":l.kind==="fib"?"#a99aff":"#80a9c8"} strokeWidth={l.kind==="trade"?2:1.2} strokeDasharray={l.kind==="pivot"?"2 5":"6 4"}/><text x={width-right+80} y={(labelYByIndex.get(i) ?? y(l.price))+4} fill={l.kind==="trade"?"#ffd17a":l.kind==="fib"?"#c9beff":"#b8d5eb"} fontSize="12" fontWeight="700">{l.name}</text></g>)}
    {timeTicks.map((index,i)=><g key={`${index}-${i}`}><line x1={x(index)} x2={x(index)} y1={height-bottom+2} y2={height-bottom+7} stroke="#7890aa"/><text x={x(index)} y={height-18} fill="#b4c4d7" fontSize="11" textAnchor={i===0?"start":i===timeTicks.length-1?"end":"middle"}>{formatTime(visible[index].time_utc)}</text></g>)}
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
  return <div className="workspace">
    <aside className="workspaceSidebar">
      <div className="sidebarCaption">INSTRUMENTS</div>
      {instruments.map(item => <button key={item.symbol} className={selected===item.symbol?"marketChoice active":"marketChoice"} onClick={()=>setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
      <div className="sidebarNote">All prices and candles must come from the verified XM MT5 feed. No external reference-market prices are substituted.</div>
    </aside>
    <section className="chartMain">
      <div className="chartHeader"><div><div className="eyebrow">AUTOMATED TRADE SETUPS</div><h1>{market.symbol} <span>· {market.name}</span></h1></div><div className="xmMarketPrice">{current?<>Bid {current.bid} / Ask {current.ask}</>: "XM PRICE UNAVAILABLE"}</div></div>
      <div className="timeframeBar" aria-label="Chart timeframe">{timeframes.map(frame=><button key={frame.value} className={timeframe===frame.value?"chosen":""} onClick={()=>setTimeframe(frame.value)}>{frame.label}</button>)}</div>
      <div className="xmChartFrame">
        <div className="xmChartMeta"><span>{data?.status==="CONNECTED"?"XM MT5 LIVE FEED":data?.status==="PARTIAL_DATA"?"XM CANDLES AVAILABLE · LIVE QUOTE UNAVAILABLE":"XM MT5 DATA UNAVAILABLE"}</span><span>{data?.trend??"TREND UNKNOWN"}</span></div>
        <PriceChart data={data} signal={signal}/>
      </div>
      <div className="xmOverlayLegend"><span>— Standard pivot levels</span><span>– – Automatic Fibonacci</span><span>— Entry / SL / TP</span></div>
      <div className="signalEmpty"><span className="amberDot"/> {signal?.status ?? "WAITING FOR VERIFIED SETUP"}<p>{signal ? `${signal.direction} · ${signal.timeframe} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"}` : "No confirmed setup is available for this instrument and timeframe. The chart will not invent trade levels."}</p></div>
      <div className="chartDisclosure">Chart candles and overlays use XM MT5 data only. If a timeframe feed is missing or stale, the chart displays DATA UNAVAILABLE rather than another broker's price.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
