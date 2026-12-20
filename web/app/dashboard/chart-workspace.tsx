"use client";

import { useMemo, useState } from "react";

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

// Indicator parameters are deliberately fixed in application code. Users can select a timeframe, not edit these settings.
const indicatorLabels = ["EMA 9 / 21 / 50", "RSI 7 / 14", "MACD 12 / 26 / 9", "Bollinger Bands", "ATR volatility filter", "VWAP (where supported)"];
const holdingLabels = ["EMA 20 / 50 / 100 / 200", "RSI 14", "MACD 12 / 26 / 9", "ADX trend strength", "ATR volatility filter", "Fibonacci + support/resistance"];

export default function ChartWorkspace({ userEmail, isAdmin }: { userEmail: string; isAdmin: boolean }) {
  const [selected, setSelected] = useState("GOLD");
  const [interval, setInterval] = useState("5");
  const [style, setStyle] = useState<"scalping" | "holding">("scalping");
  const market = instruments.find((item) => item.symbol === selected) ?? instruments[0];
  const studies = useMemo(() => style === "scalping"
    ? ["MASimple@tv-basicstudies", "RSI@tv-basicstudies", "MACD@tv-basicstudies", "BB@tv-basicstudies", "ATR@tv-basicstudies"]
    : ["MASimple@tv-basicstudies", "RSI@tv-basicstudies", "MACD@tv-basicstudies", "ADX@tv-basicstudies"], [style]);
  const chartUrl = "https://www.tradingview.com/widgetembed/?symbol=" + encodeURIComponent(market.tv) +
    "&interval=" + encodeURIComponent(interval) +
    "&hidesidetoolbar=0&symboledit=0&saveimage=0&toolbarbg=%230b1726&theme=dark&style=1&locale=en" +
    "&studies=" + encodeURIComponent(studies.join(","));

  return (
    <div className="workspace">
      <aside className="workspaceSidebar">
        <div className="sidebarCaption">INSTRUMENT WATCHLIST</div>
        {instruments.map((item) => <button key={item.symbol} className={selected === item.symbol ? "marketChoice active" : "marketChoice"} onClick={() => setSelected(item.symbol)}><span><b>{item.symbol}</b><small>{item.name}</small></span><i>↗</i></button>)}
        <div className="sidebarNote">TradingView market symbols are indicative references and may differ from XM broker pricing.</div>
      </aside>
      <section className="chartMain">
        <div className="chartHeader">
          <div><div className="eyebrow">MARKET CHART</div><h1>{market.symbol} <span>· {market.name}</span></h1></div>
          <div className="chartMode"><button className={style === "scalping" ? "selected" : ""} onClick={() => setStyle("scalping")}>Scalping</button><button className={style === "holding" ? "selected" : ""} onClick={() => setStyle("holding")}>Holding</button></div>
        </div>
        <div className="timeframeBar" aria-label="Chart timeframe">
          {timeframes.map((frame) => <button key={frame.interval} className={interval === frame.interval ? "chosen" : ""} onClick={() => setInterval(frame.interval)}>{frame.label}</button>)}
        </div>
        <div className="tradingviewFrame"><iframe title={market.symbol + " TradingView chart"} src={chartUrl} loading="lazy" allowFullScreen /></div>
        <div className="chartDisclosure">Chart is provided by TradingView using its displayed data source, not the XM MT5 feed. Prices, sessions and symbol availability can differ from XM. Confirm the broker quote before acting.</div>
        <div className="indicatorPanel"><div><div className="eyebrow">FIXED ADMIN-APPROVED INDICATORS</div><h2>{style === "scalping" ? "Scalping preset" : "Holding preset"}</h2></div><div className="indicatorChips">{(style === "scalping" ? indicatorLabels : holdingLabels).map((label) => <span key={label}>{label}</span>)}</div><small>Indicator parameters are centrally controlled. User accounts can change the chart timeframe but cannot edit indicator settings.</small></div>
        <div className="signalEmpty"><span className="amberDot" /> SIGNAL FEED NOT CONNECTED <p>No live XM trade setups are displayed until the verified MT5 market feed and signal engine are connected. No sample prices or fabricated signals are shown.</p></div>
      </section>
      <div className="workspaceTopline"><span>{userEmail}</span><span>{isAdmin ? "ADMIN ACCESS" : "ACCOUNT ACCESS"}</span></div>
    </div>
  );
}
