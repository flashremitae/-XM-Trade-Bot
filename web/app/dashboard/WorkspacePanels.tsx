"use client";

type Quote = { bid: number; ask: number; time_utc: string } | null;
type Signal = {
  symbol: string; timeframe: string; mode?: string; status: string; direction?: string | null;
  reason?: string; trend?: string; rsi14?: number; entry?: number | null; stop_loss?: number | null;
  take_profits?: number[]; risk_reward?: number[]; retest_confirmed?: boolean;
};
type ChartData = {
  status?: string; reason?: string; source?: string; trend?: string; quote?: Quote;
  quote_age_seconds?: number; pivots?: Record<string, number> | null;
  fibonacci?: { direction?: string; retracements?: Record<string, number>; entry_zone?: { low: number; high: number }; reason?: string } | null;
};
const fmt = (value: unknown) => typeof value === "number" && Number.isFinite(value)
  ? value.toLocaleString(undefined, { maximumFractionDigits: 5 }) : "—";

export default function WorkspacePanels({ symbol, timeframe, chart, signals, signalsStatus, signalsReason }: {
  symbol: string; timeframe: string; chart: ChartData | null; signals: Signal[];
  signalsStatus?: string; signalsReason?: string;
}) {
  const symbolSignals = signals.filter(item => item.symbol === symbol && ["M15", "H1"].includes(item.timeframe));
  const selectedSignal = symbolSignals.find(item => item.timeframe === timeframe) ?? symbolSignals.find(item => item.timeframe === "M15");
  const liveXm = chart?.status === "CONNECTED" && !chart?.source?.startsWith("BiQuote");
  const pivots = chart?.pivots ? Object.entries(chart.pivots) : [];
  const fib = chart?.fibonacci?.retracements ? Object.entries(chart.fibonacci.retracements) : [];
  return <div className="workspacePanels">
    <section className="workspacePanel">
      <div className="workspacePanelHeading"><div><span className="panelEyebrow">SYSTEM HEALTH</span><h2>Market data & strategy status</h2></div><span className={liveXm ? "panelStatus good" : "panelStatus paused"}>{liveXm ? "XM DATA VERIFIED" : "STRATEGY PAUSED"}</span></div>
      <div className="healthGrid">
        <article><small>Chart source</small><b>{chart?.source ?? "Checking…"}</b></article>
        <article><small>XM quote</small><b>{chart?.quote ? `Bid ${fmt(chart.quote.bid)} / Ask ${fmt(chart.quote.ask)}` : "Unavailable"}</b></article>
        <article><small>Trend</small><b>{liveXm ? chart?.trend ?? "Unknown" : "Not verified"}</b></article>
        <article><small>Signal feed</small><b>{signalsStatus ?? "Checking…"}</b></article>
      </div>
      {!liveXm && <p className="panelReason">{chart?.reason ?? signalsReason ?? "Signals require fresh, verified XM MT5 quotes and completed candles. TradingView reference prices cannot activate the strategy."}</p>}
      {liveXm && signalsReason && <p className="panelReason">{signalsReason}</p>}
    </section>

    <section className="workspacePanel">
      <div className="workspacePanelHeading"><div><span className="panelEyebrow">AUTOMATED ANALYSIS</span><h2>{symbol} signal plans</h2></div><span className="panelSubtle">M15 SCALPING · H1 POSITIONAL</span></div>
      <div className="signalTableWrap"><table className="signalTable">
        <thead><tr><th>Mode</th><th>Status</th><th>Direction</th><th>Entry</th><th>Stop loss</th><th>Targets</th><th>R:R</th></tr></thead>
        <tbody>{symbolSignals.length ? symbolSignals.map(item => <tr key={item.symbol + item.timeframe}>
          <td>{item.mode ?? (item.timeframe === "M15" ? "SCALPING" : "POSITIONAL")}<small>{item.timeframe}</small></td>
          <td><span className={item.status.startsWith("CONFIRMED") ? "signalState confirmed" : "signalState"}>{item.status}</span></td>
          <td>{item.direction ?? "—"}</td><td>{fmt(item.entry)}</td><td>{fmt(item.stop_loss)}</td>
          <td>{item.take_profits?.length ? item.take_profits.map(fmt).join(" / ") : "—"}</td>
          <td>{item.risk_reward?.length ? item.risk_reward.map(v => v.toFixed(2)).join(" / ") : "—"}</td>
        </tr>) : <tr><td colSpan={7}>No signal records returned for this instrument.</td></tr>}</tbody>
      </table></div>
      <p className="panelReason">{selectedSignal?.reason ?? "The strategy feed is loading or this instrument has no returned setup."} Signals are informational only; no orders are placed.</p>
    </section>

    <div className="analysisGrid">
      <section className="workspacePanel">
        <div className="workspacePanelHeading"><div><span className="panelEyebrow">CLASSIC FLOOR PIVOTS</span><h2>Previous daily session</h2></div></div>
        {pivots.length ? <div className="levelGrid">{pivots.map(([key, value]) => <div key={key}><small>{key}</small><b>{fmt(value)}</b></div>)}</div> : <p className="panelReason">Pivot levels are unavailable until a valid previous daily XM candle is available.</p>}
      </section>
      <section className="workspacePanel">
        <div className="workspacePanelHeading"><div><span className="panelEyebrow">FIBONACCI STRUCTURE</span><h2>Retracement levels</h2></div></div>
        {fib.length ? <div className="levelGrid">{fib.map(([key, value]) => <div key={key}><small>{Number(key) * 100}%</small><b>{fmt(value)}</b></div>)}</div> : <p className="panelReason">Fibonacci levels are unavailable until sufficient verified candles are present.</p>}
        {chart?.fibonacci?.entry_zone && <p className="panelReason">Entry zone: {fmt(chart.fibonacci.entry_zone.low)} – {fmt(chart.fibonacci.entry_zone.high)}</p>}
      </section>
    </div>

    <section className="workspacePanel">
      <div className="workspacePanelHeading"><div><span className="panelEyebrow">PERFORMANCE & HISTORY</span><h2>Verified activity record</h2></div><span className="panelStatus paused">NOT AVAILABLE YET</span></div>
      <p className="panelReason">The current system is read-only and does not yet maintain a reconciled signal-outcome or broker-deal ledger. Win rate, P&amp;L, profit factor and drawdown are therefore not displayed. No performance figures will be fabricated. Historical XM candles are market data, not completed trades.</p>
      <div className="healthGrid"><article><small>Execution mode</small><b>Demo monitoring only</b></article><article><small>Order execution</small><b>Disabled</b></article><article><small>Signal history</small><b>Outcome tracking not implemented</b></article><article><small>Trade history</small><b>No reconciled deals available</b></article></div>
    </section>
  </div>;
}
