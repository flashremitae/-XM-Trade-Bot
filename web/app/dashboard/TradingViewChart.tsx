"use client";

import { useEffect, useId, useRef } from "react";

const tradingViewSymbols: Record<string, string> = {
  GOLD: "OANDA:XAUUSD",
  SILVER: "OANDA:XAGUSD",
  BTCUSD: "BITSTAMP:BTCUSD",
  ETHUSD: "BITSTAMP:ETHUSD",
  GER40Cash: "XETR:DAX",
  US100Cash: "NASDAQ:NDX",
  US30Cash: "TVC:DJI",
};

const tradingViewIntervals: Record<string, string> = {
  M1: "1", M3: "3", M5: "5", M15: "15", M30: "30",
  H1: "60", H2: "120", H4: "240", H8: "480", D1: "D",
};

export default function TradingViewChart({
  symbol,
  timeframe,
  expanded = false,
}: {
  symbol: string;
  timeframe: string;
  expanded?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const instanceId = useId().replace(/:/g, "");
  const tvSymbol = tradingViewSymbols[symbol] ?? "OANDA:XAUUSD";
  const interval = tradingViewIntervals[timeframe] ?? "15";

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    container.replaceChildren();

    const widgetRoot = document.createElement("div");
    widgetRoot.className = "tradingview-widget-container";
    widgetRoot.style.width = "100%";
    widgetRoot.style.height = "100%";

    const widget = document.createElement("div");
    widget.className = "tradingview-widget-container__widget";
    widget.style.width = "100%";
    widget.style.height = "calc(100% - 32px)";
    widgetRoot.appendChild(widget);

    const copyright = document.createElement("div");
    copyright.className = "tradingview-widget-copyright";
    const link = document.createElement("a");
    link.href = `https://www.tradingview.com/symbols/${tvSymbol.replace(":", "-")}/`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = `${tvSymbol} chart by TradingView`;
    copyright.appendChild(link);
    widgetRoot.appendChild(copyright);

    const script = document.createElement("script");
    script.type = "text/javascript";
    script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
    script.async = true;
    script.innerHTML = JSON.stringify({
      autosize: true,
      symbol: tvSymbol,
      interval,
      timezone: "Etc/UTC",
      theme: "light",
      style: "1",
      locale: "en",
      allow_symbol_change: false,
      calendar: false,
      support_host: "https://www.tradingview.com",
      hide_side_toolbar: true,
      hide_top_toolbar: false,
      withdateranges: true,
      save_image: false,
      details: false,
      hotlist: false,
      studies: [
        { id: "MAExp@tv-basicstudies", inputs: { length: 20 } },
        { id: "MAExp@tv-basicstudies", inputs: { length: 50 } },
        { id: "RSI@tv-basicstudies", inputs: { length: 14 } },
      ],
    });
    widgetRoot.appendChild(script);
    container.appendChild(widgetRoot);

    return () => {
      container.replaceChildren();
    };
  }, [tvSymbol, interval]);

  return (
    <div
      id={`tradingview-${instanceId}`}
      ref={containerRef}
      aria-label={`TradingView chart for ${symbol} on ${timeframe}, with EMA 20, EMA 50 and RSI 14`}
      style={{
        width: "100%",
        height: expanded ? "min(78vh, 900px)" : "min(65vh, 620px)",
        minHeight: expanded ? 560 : 420,
        background: "#fff",
      }}
    />
  );
}
