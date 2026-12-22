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
type Signal = { symbol: string; status: string; direction?: string; timeframe?: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

function PriceChart({ data, signal, expanded }: { data: ChartData | null; signal?: Signal; expanded: boolean }) {
  const width = expanded ? 1500 : 1100, height = expanded ? 760 : 470;
  const left = 18, right = 245, top = 24, bottom = expanded ? 48 : 28;
  const candles = data?.candles ?? [];
  if (!candles.length) return <div className="xmChartEmpty">{data?.reason ?? "Waiting for verified market-data candles for this timeframe."}</div>;
  const visible = candles.slice(-150);
  const fibColors: Record<string,string> = {"0.236":"#e11d48","0.382":"#ea580c","0.5":"#ca8a04","0.618":"#0891b2","0.786":"#7c3aed"};
  const pivots = Object.entries(data?.pivots ?? {}).map(([name,price])=>({name,price,kind:"pivot"}));
  const fibs = Object.entries(data?.fibonacci?.retracements ?? {}).map(([ratio,price])=>({name:`FIB ${ratio}`,price,kind:"fib",color:fibColors[Number(ratio).toFixed(3)]??"#2563eb"}));
  const trades = signal?.status?.startsWith("CONFIRMED") && signal.entry ? [
    {name:"ENTRY",price:signal.entry,kind:"trade"},
    ...(signal.stop_loss?[{name:"SL",price:signal.stop_loss,kind:"trade"}]:[]),
    ...(signal.take_profits??[]).map((price,i)=>({name:`TP${i+1}`,price,kind:"trade"})),
  ] : [];
  // Keep the scale anchored to candles and trade/pivot levels, not crowded Fibonacci guides.
  const scaleLevels=[...pivots,...trades];
  const min=Math.min(...visible.map(c=>c.low),...scaleLevels.map(l=>l.price));
  const max=Math.max(...visible.map(c=>c.high),...scaleLevels.map(l=>l.price));
  const pad=(max-min)*0.09||max*0.001, lo=min-pad, hi=max+pad, plotRight=width-right;
  const x=(i:number)=>left+i*(plotRight-left)/Math.max(1,visible.length-1);
  const y=(v:number)=>top+(hi-v)*(height-top-bottom)/(hi-lo);
  const bodyW=Math.max(2,Math.min(expanded?12:8,(plotRight-left)/visible.length*0.62));
  const fibLabelYs=new Map<string,number>();
  const orderedFibs=[...fibs].sort((a,b)=>y(a.price)-y(b.price));
  let previousY=top-22;
  orderedFibs.forEach(level=>{const labelY=Math.max(y(level.price),previousY+(expanded?26:22));fibLabelYs.set(level.name,Math.min(height-bottom-4,labelY));previousY=fibLabelYs.get(level.name)!;});
  return <div className={expanded?"xmChartScroll isExpanded":"xmChartScroll"}><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Candlestick chart with highlighted Fibonacci levels and separate price labels">
    <rect x="0" y="0" width={width} height={height} fill="#ffffff"/><rect x={plotRight+1} y="0" width={right-1} height={height} fill="#f8fafc"/>
    {[0,1,2,3,4].map(i=>{const value=hi-(hi-lo)*i/4;return <g key={i}><line x1={left} x2={plotRight} y1={y(value)} y2={y(value)} stroke="#dce3ea" strokeDasharray="3 5"/><text x={plotRight+8} y={y(value)+4} fill="#334155" fontSize={expanded?15:12} fontWeight="600">{value.toFixed(2)}</text></g>;})}
    {visible.map((c,i)=>{const rising=c.close>=c.open,xx=x(i);return <g key={c.time_utc}><line x1={xx} x2={xx} y1={y(c.high)} y2={y(c.low)} stroke={rising?"#159b69":"#dc4b58"} strokeWidth={expanded?1.8:1.5}/><rect x={xx-bodyW/2} y={Math.min(y(c.open),y(c.close))} width={bodyW} height={Math.max(1,Math.abs(y(c.open)-y(c.close)))} fill={rising?"#24c78a":"#f16b76"}/></g>;})}
    {pivots.map(l=><g key={l.name}><line x1={left} x2={plotRight} y1={y(l.price)} y2={y(l.price)} stroke="#64748b" strokeWidth="1" strokeDasharray="2 5"/><text x={plotRight+100} y={y(l.price)+4} fill="#475569" fontSize={expanded?13:10}>{l.name}</text></g>)}
    {trades.map(l=><g key={l.name}><line x1={left} x2={plotRight} y1={y(l.price)} y2={y(l.price)} stroke="#b7791f" strokeWidth="2" strokeDasharray="7 3"/><text x={plotRight+100} y={y(l.price)+4} fill="#94600f" fontSize={expanded?14:11} fontWeight="700">{l.name} {l.price.toFixed(2)}</text></g>)}
    {fibs.map(l=>{const labelY=fibLabelYs.get(l.name)??y(l.price);return <g key={l.name}><line x1={left} x2={plotRight} y1={y(l.price)} y2={y(l.price)} stroke={l.color} strokeWidth={expanded?2.2:1.8} strokeDasharray="7 4"/><path d={`M ${plotRight+3} ${y(l.price)} L ${plotRight+13} ${labelY}`} stroke={l.color} strokeWidth="1.3" fill="none"/><rect x={plotRight+14} y={labelY-(expanded?12:10)} width={right-25} height={expanded?24:20} rx="4" fill={l.color}/><text x={plotRight+22} y={labelY+(expanded?5:4)} fill="#ffffff" fontSize={expanded?14:11} fontWeight="700">{l.name} · {l.price.toFixed(2)}</text></g>;})}
    <text x={left} y={height-8} fill="#64748b" fontSize={expanded?13:10}>{visible[0]?.time_utc??""}</text><text x={plotRight-4} y={height-8} fill="#64748b" fontSize={expanded?13:10} textAnchor="end">{visible[visible.length-1]?.time_utc??""}</text>
  </svg></div>;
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
        <PriceChart data={data} signal={signal} expanded={chartExpanded}/>
      </div>
      <div className="xmOverlayLegend"><span>— Standard pivot levels</span><span>– – Automatic Fibonacci</span><span>— Entry / SL / TP</span></div>
      <div className="signalEmpty"><span className="amberDot"/> {signal?.status ?? (data?.source?.startsWith("BiQuote") ? "REFERENCE CHART · XM SIGNALS NOT AVAILABLE" : "WAITING FOR VERIFIED SETUP")}<p>{signal ? `${signal.direction} · ${signal.timeframe} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"}` : data?.source?.startsWith("BiQuote") ? "BiQuote is used for chart display only. Trade signals require fresh XM MT5 data." : "No confirmed setup is available for this instrument and timeframe. The chart will not invent trade levels."}</p></div>
      {data?.status === "HISTORICAL_DATA" && <div className="signalEmpty">HISTORICAL DATA · NOT LIVE<p>These candles are restored from stored XM MT5 history. Trend, Fibonacci and pivot calculations are based on this historical dataset; do not treat them as current market conditions.</p></div>}
      <div className="chartDisclosure">XM MT5 is the primary source when connected. If your PC is off or XM candles are stale, chart display can use the separately labelled BiQuote reference feed. BiQuote prices are not XM prices and are never used for XM trade signals or order execution. Stale or unavailable data is not presented as live.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
