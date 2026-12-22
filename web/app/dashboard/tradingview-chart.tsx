"use client";

import { useEffect, useMemo, useRef } from "react";
import {
  CandlestickSeries,
  LineSeries,
  LineStyle,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";

type Candle = { time_utc: string; open: number; high: number; low: number; close: number };
type ChartData = {
  status: string;
  reason?: string;
  candles: Candle[];
  pivots?: Record<string, number> | null;
  fibonacci?: { retracements?: Record<string, number> } | null;
};
type Signal = {
  status: string;
  direction?: string;
  entry?: number;
  stop_loss?: number;
  take_profits?: number[];
};

type PriceLine = ReturnType<ISeriesApi<"Candlestick">["createPriceLine"]>;

function toChartTime(value: string): UTCTimestamp {
  return Math.floor(new Date(value).getTime() / 1000) as UTCTimestamp;
}

function calculateEma(candles: Candle[], period: number): LineData<Time>[] {
  if (candles.length < period) return [];
  const multiplier = 2 / (period + 1);
  let value = candles.slice(0, period).reduce((sum, candle) => sum + candle.close, 0) / period;
  const points: LineData<Time>[] = [{ time: toChartTime(candles[period - 1].time_utc), value }];
  for (let index = period; index < candles.length; index += 1) {
    value = candles[index].close * multiplier + value * (1 - multiplier);
    points.push({ time: toChartTime(candles[index].time_utc), value });
  }
  return points;
}

export default function TradingViewChart({
  data,
  signal,
  resetKey,
}: {
  data: ChartData | null;
  signal?: Signal;
  resetKey: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const ema20Ref = useRef<ISeriesApi<"Line"> | null>(null);
  const ema50Ref = useRef<ISeriesApi<"Line"> | null>(null);
  const priceLinesRef = useRef<PriceLine[]>([]);
  const previousResetKey = useRef<string | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      autoSize: true,
      height: 470,
      layout: {
        background: { color: "#071426" },
        textColor: "#9fb2ca",
        attributionLogo: true,
      },
      grid: {
        vertLines: { color: "#172a40" },
        horzLines: { color: "#172a40" },
      },
      rightPriceScale: { borderColor: "#263850" },
      timeScale: {
        borderColor: "#263850",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 5,
      },
      crosshair: {
        vertLine: { color: "#7892ae", labelBackgroundColor: "#29435f" },
        horzLine: { color: "#7892ae", labelBackgroundColor: "#29435f" },
      },
    });
    chartRef.current = chart;
    candleRef.current = chart.addSeries(CandlestickSeries, {
      upColor: "#24c78a",
      downColor: "#f16b76",
      borderVisible: false,
      wickUpColor: "#24c78a",
      wickDownColor: "#f16b76",
      priceLineVisible: true,
      lastValueVisible: true,
    });
    ema20Ref.current = chart.addSeries(LineSeries, {
      color: "#55b5ff",
      lineWidth: 2,
      title: "EMA 20",
      priceLineVisible: false,
      lastValueVisible: false,
    });
    ema50Ref.current = chart.addSeries(LineSeries, {
      color: "#e7b75e",
      lineWidth: 2,
      title: "EMA 50",
      priceLineVisible: false,
      lastValueVisible: false,
    });

    return () => {
      chart.remove();
      chartRef.current = null;
      candleRef.current = null;
      ema20Ref.current = null;
      ema50Ref.current = null;
      priceLinesRef.current = [];
    };
  }, []);

  const orderedCandles = useMemo(
    () => [...(data?.candles ?? [])].filter((candle) => Number.isFinite(Date.parse(candle.time_utc))).sort(
      (a, b) => Date.parse(a.time_utc) - Date.parse(b.time_utc),
    ),
    [data?.candles],
  );

  useEffect(() => {
    const chart = chartRef.current;
    const candleSeries = candleRef.current;
    if (!chart || !candleSeries) return;

    const chartCandles = orderedCandles.map((candle) => ({
      time: toChartTime(candle.time_utc),
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
    }));
    candleSeries.setData(chartCandles);
    ema20Ref.current?.setData(calculateEma(orderedCandles, 20));
    ema50Ref.current?.setData(calculateEma(orderedCandles, 50));

    for (const line of priceLinesRef.current) candleSeries.removePriceLine(line);
    priceLinesRef.current = [];

    const addLevel = (title: string, price: number, color: string, dashed = true) => {
      if (!Number.isFinite(price) || price <= 0) return;
      priceLinesRef.current.push(candleSeries.createPriceLine({
        price,
        title,
        color,
        lineWidth: title === "ENTRY" || title === "SL" || title.startsWith("TP") ? 2 : 1,
        lineStyle: dashed ? LineStyle.Dashed : LineStyle.Solid,
        axisLabelVisible: true,
        lineVisible: true,
      }));
    };

    Object.entries(data?.pivots ?? {}).forEach(([name, price]) => addLevel(name, price, "#6c91ad"));
    Object.entries(data?.fibonacci?.retracements ?? {}).forEach(([ratio, price]) => addLevel(`FIB ${ratio}`, price, "#9a8cff"));
    if (signal?.status?.startsWith("CONFIRMED")) {
      if (signal.entry) addLevel("ENTRY", signal.entry, "#f5b94c", false);
      if (signal.stop_loss) addLevel("SL", signal.stop_loss, "#f16b76", false);
      (signal.take_profits ?? []).forEach((price, index) => addLevel(`TP${index + 1}`, price, "#24c78a", false));
    }

    if (previousResetKey.current !== resetKey) {
      chart.timeScale().fitContent();
      previousResetKey.current = resetKey;
    }
  }, [data, orderedCandles, signal, resetKey]);

  return (
    <div className="xmChartScroll">
      <div ref={containerRef} className="tvChartCanvas" role="img" aria-label="TradingView Lightweight Chart using verified XM MT5 candles, EMA overlays and trade levels" />
      {orderedCandles.length === 0 && (
        <div className="xmChartEmpty">
          {data?.reason ?? "Waiting for verified XM MT5 candles for this timeframe."}
        </div>
      )}
    </div>
  );
}
