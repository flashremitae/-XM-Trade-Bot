"use client";

import { useEffect, useMemo, useRef, useState } from "react";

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
  const [windowSize, setWindowSize] = useState(80);\n  const [historyCandles, setHistoryCandles] = useState<Candle[]>([]);\n  const [historyLoading, setHistoryLoading] = useState(false);\n  const [historyError, setHistoryError] = useState("");\n  const [historyHasMore, setHistoryHasMore] = useState(true);
  const [panOffset, setPanOffset] = useState(0);
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const drag = useRef<{ x: number; offset: number } | null>(null);
  useEffect(() => { setHistoryCandles([]); setHistoryHasMore(true); setHistoryError(""); setPanOffset(0); }, [data?.symbol, data?.timeframe]);
  const baseCandles = useMemo(() => (Array.isArray(data?.candles) ? data.candles : []).filter((v): v is Candle =>
    !!v && typeof v === "object" && Number.isFinite((v as Candle).open) &&
    Number.isFinite((v as Candle).high) && Number.isFinite((v as Candle).low) &&
    Number.isFinite((v as Candle).close) && typeof (v as Candle).time_utc === "string"
  ), [data?.candles]);
  const candles = useMemo(() => { const merged = new Map<string, Candle>(); [...historyCandles, ...baseCandles].forEach(c => merged.set(new Date(c.time_utc).toISOString(), c)); return [...merged.values()].sort((a,b) => Date.parse(a.time_utc)-Date.parse(b.time_utc)); }, [baseCandles, historyCandles]);
  const loadOlderHistory = async () => {
    if (!data?.symbol || !data?.timeframe || !candles.length || historyLoading || !historyHasMore) return;
    setHistoryLoading(true); setHistoryError("");
    try {
      const before = candles[0].time_utc;
      const url = "/api/market-chart/" + encodeURIComponent(data.symbol) + "/history?timeframe=" + encodeURIComponent(data.timeframe) + "&before=" + encodeURIComponent(before);
      const response = await fetch(url, { cache: "no-store" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload?.reason ?? payload?.detail ?? "History request failed.");
      const older = Array.isArray(payload?.candles) ? payload.candles as Candle[] : [];
      if (!older.length) setHistoryHasMore(false);
      setHistoryCandles(current => { const merged = new Map(current.map(c => [new Date(c.time_utc).toISOString(), c])); older.forEach(c => merged.set(new Date(c.time_utc).toISOString(), c)); return [...merged.values()].sort((a,b) => Date.parse(a.time_utc)-Date.parse(b.time_utc)); });
      if (typeof payload?.has_more === "boolean") setHistoryHasMore(payload.has_more);
    } catch (error) { setHistoryError(error instanceof Error ? error.message : "Unable to load older candles."); }
    finally { setHistoryLoading(false); }
  };
  const visibleCandles = useMemo(() => {
    const end = Math.max(0, candles.length - panOffset);
    return candles.slice(Math.max(0, end - windowSize), end);
  }, [candles, panOffset, windowSize]);
  const view = useMemo(() => {
    const closes = visibleCandles.map(c => c.close);
    const e20 = ema(closes, 20), e50 = ema(closes, 50), rs = rsi(closes);
    if (!visibleCandles.length) return null;
    const levels: { name: string; value: number; kind: string }[] = [];
    for (const [k, v] of Object.entries(data?.pivots ?? {})) if (Number.isFinite(v)) levels.push({ name: k, value: v, kind: "pivot" });
    for (const [k, v] of Object.entries(data?.fibonacci?.retracements ?? {})) if (Number.isFinite(v)) levels.push({ name: `Fib ${Number(k) * 100}%`, value: v, kind: "fib" });
    if (signal?.entry != null && Number.isFinite(signal.entry)) levels.push({ name: "ENTRY", value: signal.entry, kind: "entry" });
    if (signal?.stop_loss != null && Number.isFinite(signal.stop_loss)) levels.push({ name: "STOP", value: signal.stop_loss, kind: "stop" });
    (signal?.take_profits ?? []).forEach((v, i) => { if (Number.isFinite(v)) levels.push({ name: `TP${i + 1}`, value: v, kind: "target" }); });
    const rawMin = Math.min(...visibleCandles.map(c => c.low), ...levels.map(l => l.value));
    const rawMax = Math.max(...visibleCandles.map(c => c.high), ...levels.map(l => l.value));
    const pad = Math.max((rawMax - rawMin) * 0.08, Math.abs(rawMax) * 0.0001, 0.00001);
    const min = rawMin - pad, max = rawMax + pad;
    const plotW = W - LEFT - RIGHT, plotH = H - TOP - BOTTOM;
    const x = (i: number) => LEFT + (i + 0.5) * plotW / visibleCandles.length;
    const y = (v: number) => TOP + (max - v) / (max - min) * plotH;
    const line = (values: (number | null)[]) => values.map((v, i) => v == null ? "" : `${x(i)},${y(v)}`).filter(Boolean).join(" ");
    const rsiLine = rs.map((v, i) => v == null ? "" : `${x(i)},${24 + (100 - v) / 100 * 78}`).filter(Boolean).join(" ");
    return { min, max, x, y, plotW, plotH, line20: line(e20), line50: line(e50), rsiLine, levels };
  }, [visibleCandles, data?.pivots, data?.fibonacci, signal]);
  const emptyMessage = data?.reason ?? (data?.status === "REFERENCE_ONLY" ? "Reference-only prices are disabled here. Waiting for verified XM MT5 candles." : "Waiting for verified XM MT5 candles for this timeframe.");
  if (!view || !candles.length || !data?.source?.includes("XM MT5")) return <div className="xmNativeChartEmpty"><b>{data?.status === "REFERENCE_ONLY" ? "XM MT5 DATA NOT AVAILABLE" : "XM MT5 CANDLES NOT AVAILABLE"}</b><span>{emptyMessage}</span><small>External reference feeds are not substituted into this chart.</small></div>;
  const candleWidth = Math.max(2, Math.min(12, view.plotW / visibleCandles.length * 0.62));
  const hovered = hoveredIndex == null ? null : visibleCandles[hoveredIndex] ?? null;
  const handlePointerDown = (event: React.PointerEvent<SVGSVGElement>) => { drag.current = { x: event.clientX, offset: panOffset }; event.currentTarget.setPointerCapture(event.pointerId); };
  const handlePointerMove = (event: React.PointerEvent<SVGSVGElement>) => { const rect = event.currentTarget.getBoundingClientRect(); const px = (event.clientX - rect.left) / rect.width * W; if (drag.current && (event.buttons & 1)) { const delta = Math.round((drag.current.x - event.clientX) / rect.width * W / (view.plotW / visibleCandles.length)); if (Math.abs(delta) > 0) setPanOffset(Math.max(0, Math.min(candles.length - 10, drag.current.offset + delta))); return; } const index = Math.floor((px - LEFT) / (view.plotW / visibleCandles.length)); setHoveredIndex(index >= 0 && index < visibleCandles.length ? index : null); };
  const handlePointerUp = () => { drag.current = null; };
  return <div className={expanded ? "xmNativeChart expanded" : "xmNativeChart"}>
    <div className="xmChartToolbar"><div className="xmChartControls"><button type="button" onClick={() => setWindowSize(v => Math.max(20, v - 10))}>＋</button><button type="button" onClick={() => setWindowSize(v => Math.min(200, v + 10))}>－</button><button type="button" onClick={() => { setWindowSize(80); setPanOffset(0); setHoveredIndex(null); }}>Reset view</button><button type="button" onClick={loadOlderHistory} disabled={historyLoading || !historyHasMore}>{historyLoading ? "Loading…" : historyHasMore ? "Load older history" : "No older history"}</button><span>{visibleCandles.length} candles</span></div>{hovered && <div className="xmCandleReadout"><b>{new Date(hovered.time_utc).toLocaleString()}</b><span>O {fmt(hovered.open)}</span><span>H {fmt(hovered.high)}</span><span>L {fmt(hovered.low)}</span><span>C {fmt(hovered.close)}</span></div>}</div>
    {historyError && <div className="xmHistoryError" role="status">{historyError}</div>}\n    <div className="xmNativeLegend"><span><i className="legendCandle" /> XM MT5 candles</span><span><i className="legendEma20" /> EMA 20</span><span><i className="legendEma50" /> EMA 50</span><span><i className="legendRsi" /> RSI 14</span></div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Interactive XM MT5 candlestick chart" style={{ touchAction: "none" }} onWheel={event => { event.preventDefault(); setWindowSize(v => Math.max(20, Math.min(200, v + (event.deltaY > 0 ? 10 : -10)))); }} onPointerDown={handlePointerDown} onPointerMove={handlePointerMove} onPointerUp={handlePointerUp} onPointerCancel={handlePointerUp} onPointerLeave={() => { if (!drag.current) setHoveredIndex(null); }}>
      {[0,1,2,3,4].map(i => { const val = view.min + (view.max-view.min)*i/4; const yy=view.y(val); return <g key={i}><line x1={LEFT} x2={W-RIGHT} y1={yy} y2={yy} className="xmGridLine"/><text x={W-RIGHT+8} y={yy+4} className="xmAxisText">{fmt(val)}</text></g>; })}
      {visibleCandles.map((c,i) => { const x=view.x(i), up=c.close>=c.open, top=view.y(Math.max(c.open,c.close)), bottom=view.y(Math.min(c.open,c.close)); return <g key={c.time_utc}><line x1={x} x2={x} y1={view.y(c.high)} y2={view.y(c.low)} className={up?"xmCandleUp":"xmCandleDown"}/><rect x={x-candleWidth/2} y={top} width={candleWidth} height={Math.max(1,bottom-top)} className={up?"xmCandleBodyUp":"xmCandleBodyDown"}/></g>; })}
      {hoveredIndex != null && hoveredIndex < visibleCandles.length && <line x1={view.x(hoveredIndex)} x2={view.x(hoveredIndex)} y1={TOP} y2={H-BOTTOM} className="xmCrosshair"/>}
      <polyline points={view.line20} className="xmEma20" fill="none"/><polyline points={view.line50} className="xmEma50" fill="none"/>
      {view.levels.map((l,i) => <g key={l.name}><line x1={LEFT} x2={W-RIGHT} y1={view.y(l.value)} y2={view.y(l.value)} className={`xmLevel xmLevel-${l.kind}`}/><text x={W-RIGHT+7} y={view.y(l.value)-3-(i%2)*8} className="xmLevelText">{l.name}</text></g>)}
      <text x={LEFT} y={H-9} className="xmAxisText">{new Date(visibleCandles[0].time_utc).toLocaleString()}</text><text x={W-RIGHT-130} y={H-9} className="xmAxisText">{new Date(visibleCandles[visibleCandles.length-1].time_utc).toLocaleString()}</text>
    </svg>
    <div className="xmRsiHeader"><b>RSI 14</b><span>30 / 70 reference levels</span></div>
    <svg viewBox={`0 0 ${W} 126`} role="img" aria-label="RSI 14 indicator">
      {[30,50,70].map(v => { const yy=24+(100-v)/100*78; return <g key={v}><line x1={LEFT} x2={W-RIGHT} y1={yy} y2={yy} className={v===50?"xmGridLine":"xmRsiGuide"}/><text x={W-RIGHT+8} y={yy+4} className="xmAxisText">{v}</text></g>; })}
      <polyline points={view.rsiLine} className="xmRsiLine" fill="none"/>
    </svg>
    <div className="xmChartFooter">Source: {data.source} · {visibleCandles.length} visible / {candles.length} stored candles ({historyCandles.length} loaded from older history) · Updated automatically every 10 seconds</div>
  </div>;
}
