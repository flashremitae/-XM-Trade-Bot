"use client";

import { useEffect, useState } from "react";

type Frame = {
  status: string;
  candle_count: number;
  required_candles: number;
  latest_candle_utc: string | null;
  age_seconds: number | null;
  freshness_limit_seconds: number;
  pivot_data_available: boolean;
};
type Instrument = {
  symbol: string;
  display_name: string;
  quote: { status: string; age_seconds: number | null; latest_quote_utc: string | null; freshness_limit_seconds: number };
  timeframes: Record<string, Frame>;
};
type Payload = {
  generated_at_utc: string;
  environment: string;
  order_execution_enabled: false;
  candle_restore: { status: string; requested_series: number; restored_series: number; restored_candles: number; completed_at?: string | null; error_type?: string | null };
  instruments: Instrument[];
};

function ageLabel(seconds: number | null) {
  if (seconds === null) return "—";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m`;
  return `${(seconds / 3600).toFixed(1)}h`;
}

function Status({ value }: { value: string }) {
  const color = value === "FRESH" ? "#15803d" : value === "STALE" ? "#b45309" : value === "INSUFFICIENT_HISTORY" ? "#a16207" : "#b91c1c";
  return <span style={{ color, fontWeight: 700, whiteSpace: "nowrap" }}>{value.replaceAll("_", " ")}</span>;
}

export default function MarketDataDiagnostics() {
  const [data, setData] = useState<Payload | null>(null);
  const [error, setError] = useState("");
  const [updated, setUpdated] = useState("");

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const response = await fetch("/api/diagnostics", { cache: "no-store" });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || "Diagnostics could not be loaded.");
        if (active) {
          setData(payload);
          setError("");
          setUpdated(new Date().toLocaleTimeString());
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Diagnostics could not be loaded.");
      }
    };
    void load();
    const timer = window.setInterval(load, 15000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  return <section style={{ margin: "24px 0", padding: "20px", border: "1px solid var(--line, #333)", borderRadius: "14px", background: "var(--panel, rgba(127,127,127,.06))", overflowX: "auto" }}>
    <div style={{ display: "flex", justifyContent: "space-between", gap: "12px", flexWrap: "wrap", alignItems: "center" }}>
      <div><div className="eyebrow">ADMIN ONLY · READ-ONLY</div><h2 style={{ margin: "6px 0" }}>Central MT5 data diagnostics</h2></div>
      <span style={{ fontSize: "12px", opacity: .75 }}>Refreshes every 15 seconds · Updated {updated || "—"}</span>
    </div>
    {error && <p role="alert" style={{ color: "#b45309" }}>{error}</p>}
    {!data && !error && <p>Loading per-instrument feed diagnostics…</p>}
    {data && <>
      <div style={{ display: "flex", gap: "18px", flexWrap: "wrap", margin: "12px 0 18px", fontSize: "13px" }}>
        <span>Restore: <b>{data.candle_restore.status}</b></span>
        <span>Stored series: <b>{data.candle_restore.restored_series}/{data.candle_restore.requested_series}</b></span>
        <span>Restored candles: <b>{data.candle_restore.restored_candles}</b></span>
        <span>Execution: <b>DISABLED</b></span>
      </div>
      <table style={{ width: "100%", borderCollapse: "collapse", minWidth: "760px", fontSize: "13px" }}>
        <thead><tr style={{ textAlign: "left", borderBottom: "1px solid var(--line, #555)" }}>
          {["Instrument", "Quote", "M1", "M3", "M5", "M15", "M30", "H1", "H2", "H4", "H8", "D1 / pivots"].map(label => <th key={label} style={{ padding: "10px 8px" }}>{label}</th>)}
        </tr></thead>
        <tbody>{data.instruments.map(item => <tr key={item.symbol} style={{ borderBottom: "1px solid var(--line, rgba(127,127,127,.2))" }}>
          <td style={{ padding: "10px 8px" }}><b>{item.symbol}</b><div style={{ opacity: .7 }}>{item.display_name}</div></td>
          <td style={{ padding: "10px 8px" }}><Status value={item.quote.status}/><div style={{ opacity: .7 }}>{ageLabel(item.quote.age_seconds)} old</div></td>
          {(["M1", "M3", "M5", "M15", "M30", "H1", "H2", "H4", "H8", "D1"] as const).map(frame => {
            const value = item.timeframes[frame];
            return <td key={frame} style={{ padding: "10px 8px" }}>
              <Status value={value.status}/>
              <div style={{ opacity: .75 }}>{value.candle_count}/{value.required_candles} candles</div>
              <div style={{ opacity: .65 }}>{ageLabel(value.age_seconds)} old</div>
              {frame === "D1" && <div style={{ opacity: .75 }}>Pivots: {value.pivot_data_available ? "available" : "unavailable"}</div>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
      <p style={{ fontSize: "12px", opacity: .7, marginBottom: 0 }}>FRESH means the latest completed candle is within its timeframe freshness limit and the stored history meets the requirement (60 candles for intraday frames; one completed daily candle for D1 pivots). Strategy signals remain limited to M15 and H1.</p>
    </>}
  </section>;
}
