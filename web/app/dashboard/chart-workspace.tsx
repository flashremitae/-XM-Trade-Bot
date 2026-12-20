"use client";

import { useEffect, useMemo, useRef, useState } from "react";

const instruments = [
  { symbol: "GOLD", name: "Gold" }, { symbol: "SILVER", name: "Silver" },
  { symbol: "BTCUSD", name: "Bitcoin / USD" }, { symbol: "ETHUSD", name: "Ethereum / USD" },
  { symbol: "GER40Cash", name: "Germany 40" }, { symbol: "US100Cash", name: "US 100" },
  { symbol: "US30Cash", name: "Wall Street 30" }, { symbol: "US500Cash", name: "US 500" },
  { symbol: "NETH25Cash", name: "Netherlands 25" }, { symbol: "OILCash", name: "WTI Oil" },
];
const timeframes = [
  { label: "1m", value: "M1" }, { label: "3m", value: "M3" }, { label: "5m", value: "M5" },
  { label: "15m", value: "M15" }, { label: "30m", value: "M30" }, { label: "1H", value: "H1" },
  { label: "2H", value: "H2" }, { label: "4H", value: "H4" }, { label: "8H", value: "H8" },
  { label: "1D", value: "D1" },
];
type Candle = { time_utc: string; open: number; high: number; low: number; close: number };
type ChartData = {
  status: string; reason?: string; trend?: string; candles: Candle[];
  quote?: { bid: number; ask: number; time_utc: string } | null;
  pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: {low:number;high:number}; stop_loss?:number; take_profits?:number[] } | null;
};
type Signal = { symbol: string; status: string; direction?: string; timeframe?: string; entry?: number; stop_loss?: number; take_profits?: number[]; risk_reward?: number[] };

const tradingViewSymbols: Record<string, string> = {
  GOLD: "OANDA:XAUUSD", SILVER: "OANDA:XAGUSD", BTCUSD: "BITSTAMP:BTCUSD", ETHUSD: "BITSTAMP:ETHUSD",
  GER40Cash: "CAPITALCOM:DE40", US100Cash: "CAPITALCOM:US100", US30Cash: "CAPITALCOM:US30",
  US500Cash: "CAPITALCOM:US500", NETH25Cash: "TVC:AEX", OILCash: "TVC:USOIL",
};
const tradingViewIntervals: Record<string, string> = { M1: "1", M3: "3", M5: "5", M15: "15", M30: "30", H1: "60", H2: "120", H4: "240", H8: "480", D1: "D" };

function TradingViewAdvancedChart({ symbol, timeframe }: { symbol: string; timeframe: string }) {
  const host = useRef<HTMLDivElement>(null);
  const tvSymbol = tradingViewSymbols[symbol];
  useEffect(() => {
    const root = host.current;
    if (!root || !tvSymbol) return;
    root.replaceChildren();
    const widget = document.createElement("div");
    widget.className = "tradingview-widget-container__widget";
    widget.style.height = "calc(100% - 32px)";
    widget.style.width = "100%";
    const credit = document.createElement("div");
    credit.className = "tradingview-widget-copyright";
    const link = document.createElement("a");
    link.href = "https://www.tradingview.com/symbols/" + encodeURIComponent(tvSymbol) + "/";
    link.target = "_blank";
    link.rel = "noopener nofollow";
    link.textContent = symbol + " chart";
    credit.append(link, document.createTextNode(" · TradingView"));
    const script = document.createElement("script");
    script.type = "text/javascript";
    script.async = true;
    script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
    script.innerHTML = JSON.stringify({
      autosize: true, symbol: tvSymbol, interval: tradingViewIntervals[timeframe] ?? "15",
      timezone: "Etc/UTC", theme: "dark", style: "1", locale: "en", withdateranges: true,
      hide_side_toolbar: false, allow_symbol_change: false, save_image: false, calendar: false,
      support_host: "https://www.tradingview.com"
    });
    root.append(widget, credit, script);
    return () => { root.replaceChildren(); };
  }, [tvSymbol, symbol, timeframe]);
  if (!tvSymbol) return <div className="xmChartEmpty">No TradingView reference symbol is configured for this instrument.</div>;
  return <div ref={host} className="tradingview-widget-container" style={{ width: "100%", height: 470 }} />;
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
        <div className="xmChartMeta"><span>TRADINGVIEW REFERENCE CHART · XM MT5 SIGNAL DATA {data?.status==="CONNECTED"?"CONNECTED":data?.status==="PARTIAL_DATA"?"PARTIAL":"UNAVAILABLE"}</span><span>{data?.trend??"TREND UNKNOWN"}</span></div>
        <TradingViewAdvancedChart symbol={selected} timeframe={timeframe}/>
      </div>
      <div className="xmOverlayLegend"><span>— Standard pivot levels</span><span>– – Automatic Fibonacci</span><span>— Entry / SL / TP</span></div>
      <div className="signalEmpty"><span className="amberDot"/> {signal?.status ?? "WAITING FOR VERIFIED SETUP"}<p>{signal ? `${signal.direction} · ${signal.timeframe} · Entry ${signal.entry ?? "—"} · SL ${signal.stop_loss ?? "—"} · TP ${(signal.take_profits ?? []).join(" / ") || "—"}` : "No confirmed setup is available for this instrument and timeframe. The chart will not invent trade levels."}</p></div>
      <div className="chartDisclosure">The embedded TradingView chart is a reference-market display and may differ from XM quotes. Automated signals and trade levels continue to use verified XM MT5 data only. If XM data is missing or stale, no signal is fabricated. Order execution remains disabled.</div>
      <div className="xmUpdated">Last refresh: {updated ? new Date(updated).toLocaleTimeString() : "—"} · Auto-refresh 10 seconds · Order execution disabled</div>
    </section>
    <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin?"ADMIN ACCESS":"ACCOUNT ACCESS"}</span></div>
  </div>;
}
