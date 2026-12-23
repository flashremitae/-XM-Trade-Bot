"use client";

import { useMemo } from "react";

type Candle = { time_utc: string; open: number; high: number; low: number; close: number };
type Signal = { status?: string; direction?: string; entry?: number | null; stop_loss?: number | null; take_profits?: number[] };
type ChartData = {
  status?: string; reason?: string; source?: string; candles?: unknown[];
  pivots?: Record<string, number> | null;
  fibonacci?: { retracements?: Record<string, number> } | null;
};
const W = 1100, H = 470, LEFT = 24, RIGHT = 92, TOP = 24, BOTTOM = 34;
const fmt = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 5 });
function ema(values: number[], period: number) {
  const out: (number | null)[] = Array(values.length).fill(null);
  if (values.length < period) return out;
  let value = values.slice(0, period).reduce((a, b) => a + b, 0) / period;
  out[period - 1] = value;
  const k = 2 / (period + 1);
  for (let i = period; i < values.length; i++) { value = values[i] * k + value * (1 - k); out[i] = value; }
  return out;
}
function rsi(values: number[], period = 14) {
  const out: (number | null)[] = Array(values.length).fill(null);
  if (values.length <= period) return out;
  let gains = 0, losses = 0;
  for (let i = 1; i <= period; i++) { const d = values[i] - values[i - 1]; gains += Math.max(d, 0); losses += Math.max(-d, 0); }
  let avgGain = gains / period, avgLoss = losses / period;
  out[period] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  for (let i = period + 1; i < values.length; i++) {
    const d = values[i] - values[i - 1];
    avgGain = (avgGain * (period - 1) + Math.max(d, 0)) / period;
    avgLoss = (avgLoss * (period - 1) + Math.max(-d, 0)) / period;
    out[i] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  }
  return out;
}
export default function XmCandlestickChart({ data, signal, expanded = false }: {
  data: ChartData | null; signal?: Signal; expanded?: boolean;
}) {
  const candles = useMemo(() => (Array.isArray(data?.candles) ? data.candles : []).filter((v): v is Candle =>
    !!v && typeof v === "object" && Number.isFinite((v as Candle).open) &&
    Number.isFinite((v as Candle).high) && Number.isFinite((v as Candle).low) &&
    Number.isFinite((v as Candle).close) && typeof (v as Candle).time_utc === "string"
  ), [data?.candles]);
  const view = useMemo(() => {
    const closes = candles.map(c => c.close);
    const e20 = ema(closes, 20), e50 = ema(closes, 50), rs = rsi(closes);
    if (!candles.length) return null;
    const levels: { name: string; value: number; kind: string }[] = [];
    for (const [k, v] of Object.entries(data?.pivots ?? {})) if (Number.isFinite(v)) levels.push({ name: k, value: v, kind: "pivot" });
    for (const [k, v] of Object.entries(data?.fibonacci?.retracements ?? {})) if (Number.isFinite(v)) levels.push({ name: `Fib ${Number(k) * 100}%`, value: v, kind: "fib" });
    if (signal?.entry != null && Number.isFinite(signal.entry)) levels.push({ name: "ENTRY", value: signal.entry, kind: "entry" });
    if (signal?.stop_loss != null && Number.isFinite(signal.stop_loss)) levels.push({ name: "STOP", value: signal.stop_loss, kind: "stop" });
    (signal?.take_profits ?? []).forEach((v, i) => { if (Number.isFinite(v)) levels.push({ name: `TP${i + 1}`, value: v, kind: "target" }); });
    const rawMin = Math.min(...candles.map(c => c.low), ...levels.map(l => l.value));
    const rawMax = Math.max(...candles.map(c => c.high), ...levels.map(l => l.value));
    const pad = Math.max((rawMax - rawMin) * 0.08, Math.abs(rawMax) * 0.0001, 0.00001);
    const min = rawMin - pad, max = rawMax + pad;
    const plotW = W - LEFT - RIGHT, plotH = H - TOP - BOTTOM;
    const x = (i: number) => LEFT + (i + 0.5) * plotW / candles.length;
    const y = (v: number) => TOP + (max - v) / (max - min) * plotH;
    const line = (values: (number | null)[]) => values.map((v, i) => v == null ? "" : `${x(i)},${y(v)}`).filter(Boolean).join(" ");
    const rsiLine = rs.map((v, i) => v == null ? "" : `${x(i)},${24 + (100 - v) / 100 * 78}`).filter(Boolean).join(" ");
    return { min, max, x, y, plotW, plotH, line20: line(e20), line50: line(e50), rsiLine, levels };
  }, [candles, data?.pivots, data?.fibonacci, signal]);
  const emptyMessage = data?.reason ?? (data?.status === "REFERENCE_ONLY" ? "Reference-only prices are disabled here. Waiting for verified XM MT5 candles." : "Waiting for verified XM MT5 candles for this timeframe.");
  if (!view || !candles.length || !data?.source?.includes("XM MT5")) return <div className="xmNativeChartEmpty"><b>{data?.status === "REFERENCE_ONLY" ? "XM MT5 DATA NOT AVAILABLE" : "XM MT5 CANDLES NOT AVAILABLE"}</b><span>{emptyMessage}</span><small>External reference feeds are not substituted into this chart.</small></div>;
  const candleWidth = Math.max(2, Math.min(12, view.plotW / candles.length * 0.62));
  return <div className={expanded ? "xmNativeChart expanded" : "xmNativeChart"}>
    <div className="xmNativeLegend"><span><i className="legendCandle" /> XM MT5 candles</span><span><i className="legendEma20" /> EMA 20</span><span><i className="legendEma50" /> EMA 50</span><span><i className="legendRsi" /> RSI 14</span></div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="XM MT5 candlestick chart with EMA 20, EMA 50 and trade levels">
      {[0,1,2,3,4].map(i => { const val = view.min + (view.max-view.min)*i/4; const yy=view.y(val); return <g key={i}><line x1={LEFT} x2={W-RIGHT} y1={yy} y2={yy} className="xmGridLine"/><text x={W-RIGHT+8} y={yy+4} className="xmAxisText">{fmt(val)}</text></g>; })}
      {candles.map((c,i) => { const x=view.x(i), up=c.close>=c.open, top=view.y(Math.max(c.open,c.close)), bottom=view.y(Math.min(c.open,c.close)); return <g key={c.time_utc}><line x1={x} x2={x} y1={view.y(c.high)} y2={view.y(c.low)} className={up?"xmCandleUp":"xmCandleDown"}/><rect x={x-candleWidth/2} y={top} width={candleWidth} height={Math.max(1,bottom-top)} className={up?"xmCandleBodyUp":"xmCandleBodyDown"}/></g>; })}
      <polyline points={view.line20} className="xmEma20" fill="none"/><polyline points={view.line50} className="xmEma50" fill="none"/>
      {view.levels.map((l,i) => <g key={l.name}><line x1={LEFT} x2={W-RIGHT} y1={view.y(l.value)} y2={view.y(l.value)} className={`xmLevel xmLevel-${l.kind}`}/><text x={W-RIGHT+7} y={view.y(l.value)-3-(i%2)*8} className="xmLevelText">{l.name}</text></g>)}
      <text x={LEFT} y={H-9} className="xmAxisText">{new Date(candles[0].time_utc).toLocaleString()}</text><text x={W-RIGHT-130} y={H-9} className="xmAxisText">{new Date(candles[candles.length-1].time_utc).toLocaleString()}</text>
    </svg>
    <div className="xmRsiHeader"><b>RSI 14</b><span>30 / 70 reference levels</span></div>
    <svg viewBox={`0 0 ${W} 126`} role="img" aria-label="RSI 14 indicator">
      {[30,50,70].map(v => { const yy=24+(100-v)/100*78; return <g key={v}><line x1={LEFT} x2={W-RIGHT} y1={yy} y2={yy} className={v===50?"xmGridLine":"xmRsiGuide"}/><text x={W-RIGHT+8} y={yy+4} className="xmAxisText">{v}</text></g>; })}
      <polyline points={view.rsiLine} className="xmRsiLine" fill="none"/>
    </svg>
    <div className="xmChartFooter">Source: {data.source} · {candles.length} completed candles · Updated automatically every 10 seconds</div>
  </div>;
}
