"use client";

import { useEffect, useMemo, useRef, useState } from "react";

const instruments = [
  { symbol: "GOLD", name: "Gold", tv: "OANDA:XAUUSD" },
  { symbol: "SILVER", name: "Silver", tv: "OANDA:XAGUSD" },
  { symbol: "BTCUSD", name: "Bitcoin / USD", tv: "COINBASE:BTCUSD" },
  { symbol: "ETHUSD", name: "Ethereum / USD", tv: "COINBASE:ETHUSD" },
  { symbol: "GER40Cash", name: "Germany 40", tv: "XETR:DAX" },
  { symbol: "US100Cash", name: "US 100", tv: "CAPITALCOM:US100" },
  { symbol: "US30Cash", name: "Wall Street 30", tv: "CAPITALCOM:US30" },
  { symbol: "US500Cash", name: "US 500", tv: "CAPITALCOM:US500" },
  { symbol: "NETH25Cash", name: "Netherlands 25", tv: "EURONEXT:NL25" },
  { symbol: "OILCash", name: "WTI Oil", tv: "TVC:USOIL" },
];

const timeframes = [
  { label: "1m", interval: "1" }, { label: "3m", interval: "3" },
  { label: "5m", interval: "5" }, { label: "15m", interval: "15" },
  { label: "30m", interval: "30" }, { label: "1H", interval: "60" },
  { label: "2H", interval: "120" }, { label: "4H", interval: "240" },
  { label: "8H", interval: "480" }, { label: "24H", interval: "1D" },
];

const scalpStudies = [
  "MAExp@tv-basicstudies", "RSI@tv-basicstudies", "MACD@tv-basicstudies",
  "BB@tv-basicstudies", "ATR@tv-basicstudies", "VWAP@tv-basicstudies",
];
const holdingStudies = [
  "MAExp@tv-basicstudies", "RSI@tv-basicstudies", "MACD@tv-basicstudies",
  "ADX@tv-basicstudies", "ATR@tv-basicstudies", "PivotPointsStandard@tv-basicstudies",
];

function TradingViewChart({ symbol, interval, style }: { symbol: string; interval: string; style: "scalping" | "holding" }) {
  const container = useRef<HTMLDivElement>(null);
  const studies = style === "scalping" ? scalpStudies : holdingStudies;
  const config = useMemo(() => ({
    autosize: true,
    symbol,
    interval,
    timezone: "Etc/UTC",
    theme: "dark",
    style: "1",
    locale: "en",
    withdateranges: false,
    hide_side_toolbar: false,
    hide_top_toolbar: false,
    hide_legend: true,
    allow_symbol_change: false,
    save_image: false,
    calendar: false,
    studies,
    support_host: "https://www.tradingview.com",
  }), [symbol, interval, style]);

  useEffect(() => {
    const host = container.current;
    if (!host) return;
    host.replaceChildren();
    const widget = document.createElement("div");
    widget.className = "tradingview-widget-container__widget";
    widget.style.height = "100%";
    widget.style.width = "100%";
    const script = document.createElement("script");
    script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
    script.type = "text/javascript";
    script.async = true;
    script.text = JSON.stringify(config);
    host.append(widget, script);
    return () => host.replaceChildren();
  }, [config]);

  return <div className="tradingview-widget-container tradingviewFrame" ref={container} />;
}

const indicatorLabels = ["EMA trend", "RSI momentum", "MACD", "Bollinger Bands", "ATR volatility", "VWAP (scalping)", "Fibonacci retracement tool"];
const holdingLabels = ["EMA trend", "RSI 14", "MACD", "ADX trend strength", "ATR volatility", "Pivot levels", "Fibonacci retracement tool"];

export default function ChartWorkspace({ userEmail, isAdmin }: { userEmail: string; isAdmin: boolean }) {
  const [selected, setSelected] = useState("GOLD");
  const [interval, setInterval] = useState("5");
  const [style, setStyle] = useState<"scalping" | "holding">("scalping");
  const market = instruments.find((item) => item.symbol === selected) ?? instruments[0];

  return (
    <div className="workspace">
      <aside className="workspaceSidebar">
        <div className="sidebarCaption">INSTRUMENT WATCHLIST</div>
        {instruments.map((item) => <button key={item.symbol} className={selected === item.symbol ? "marketChoice active" : "marketChoice"} onClick={() => setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
        <div className="sidebarNote">TradingView symbols are reference markets and may not match XM's exact CFD contract, spread or quote.</div>
      </aside>
      <section className="chartMain">
        <div className="chartHeader">
          <div><div className="eyebrow">MARKET CHART</div><h1>{market.symbol} <span>· {market.name}</span></h1></div>
          <div className="chartMode"><button className={style === "scalping" ? "selected" : ""} onClick={() => setStyle("scalping")}>Scalping</button><button className={style === "holding" ? "selected" : ""} onClick={() => setStyle("holding")}>Holding</button></div>
        </div>
        <div className="timeframeBar" aria-label="Chart timeframe">
          {timeframes.map((frame) => <button key={frame.interval} className={interval === frame.interval ? "chosen" : ""} onClick={() => setInterval(frame.interval)}>{frame.label}</button>)}
        </div>
        <TradingViewChart symbol={market.tv} interval={interval} style={style} />
        <div className="chartDisclosure">TradingView supplies this embedded chart and its displayed market data. It is not the XM MT5 feed; symbols, prices, trading sessions and spreads may differ from XM. Confirm the broker quote before acting.</div>
        <div className="indicatorPanel"><div><div className="eyebrow">INDICATOR DOCK · BELOW CHART</div><h2>{style === "scalping" ? "Scalping indicators" : "Holding indicators"}</h2></div><div className="indicatorChips">{(style === "scalping" ? indicatorLabels : holdingLabels).map((label) => <span key={label}>{label}</span>)}</div><small>The existing candlestick studies and presets are unchanged. RSI, MACD and other pane indicators remain in their TradingView indicator panes; this dock is only a legend. Use the chart drawing toolbar and choose Fibonacci Retracement to draw a swing manually.</small></div>
        <div className="fibNotice"><b>FIBONACCI RETRACEMENT</b><span>Drawing tool available in the chart toolbar. Automatic BUY/SELL Fibonacci levels and trade overlays will appear only when verified XM candle data is connected.</span></div>
        <div className="signalEmpty"><span className="amberDot" /> XM SIGNAL FEED NOT CONNECTED <p>Trade markers, entry, stop-loss and targets will appear after the verified XM MT5 feed and signal engine are connected. No sample prices or fabricated signals are displayed.</p></div>
      </section>
      <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin ? "ADMIN ACCESS" : "ACCOUNT ACCESS"}</span></div>
    </div>
  );
}
