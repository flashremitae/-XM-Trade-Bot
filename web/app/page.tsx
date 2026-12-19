const markets = [
  ["BTCUSD", "Bitcoin / US Dollar"], ["ETHUSD", "Ethereum / US Dollar"],
  ["GOLD", "Gold"], ["SILVER", "Silver"], ["GER40Cash", "Germany 40"],
  ["US100Cash", "US 100"], ["US30Cash", "Wall Street 30"], ["US500Cash", "US 500"],
  ["NETH25Cash", "Netherlands 25"], ["OILCash", "WTI Oil"],
];

function Metric({ label, value, hint }: { label: string; value: string; hint: string }) {
  return <article className="metric"><span>{label}</span><strong>{value}</strong><small>{hint}</small></article>;
}

export default function Home() {
  return <main className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="brandMark">XM</span><div><b>TRADE BOT</b><small>DEMO CONTROL CENTER</small></div></div>
      <nav><a className="active">▦　Dashboard</a><a>◉　Markets</a><a>▤　Open trades</a><a>◷　Trade history</a><a>⚙　Strategy & risk</a><a>♙　Settings</a></nav>
      <div className="sideNote"><span className="dot amber"/> DEMO ENVIRONMENT ONLY<br/><small>Order execution remains disabled until separately tested and enabled.</small></div>
    </aside>
    <section className="content">
      <header className="topbar"><div><p className="eyebrow">PRIVATE WORKSPACE</p><h1>Trading dashboard</h1></div><div className="topStatus"><span className="dot amber"/> Awaiting live MT5 feed <b>DEMO</b></div></header>
      <section className="metrics">
        <Metric label="MT5 CONNECTION" value="Not verified" hint="Waiting for Windows bridge"/>
        <Metric label="MARKET DATA" value="No live quotes" hint="Freshness checks active"/>
        <Metric label="AUTO TRADING" value="Disabled" hint="Demo execution not implemented"/>
        <Metric label="OPEN POSITIONS" value="—" hint="No account positions loaded"/>
      </section>
      <section className="mainGrid">
        <article className="panel chartPanel">
          <div className="panelHead"><div><span className="eyebrow">MARKET CHART</span><h2>BTCUSD <small>· M15</small></h2></div><span className="pill muted">Awaiting candles</span></div>
          <div className="chartPlaceholder"><div className="gridLines"/><div className="chartIcon">⌁</div><b>Live chart will appear when validated MT5 candles arrive</b><span>No sample prices are shown as live data.</span></div>
          <div className="legend"><span><i className="blue"/> EMA 50</span><span><i className="orange"/> EMA 200</span><span><i className="purple"/> RSI 14</span></div>
        </article>
        <article className="panel signalPanel">
          <span className="eyebrow">STRATEGY ENGINE</span><h2>Signal status</h2>
          <div className="signalState"><span className="signalIcon">Ⅱ</span><div><b>NO TRADE</b><small>Waiting for fresh, confirmed data</small></div></div>
          <dl><div><dt>H1 trend</dt><dd>Unknown</dd></div><div><dt>M15 confirmation</dt><dd>Unknown</dd></div><div><dt>RSI (14)</dt><dd>—</dd></div><div><dt>Last signal</dt><dd>—</dd></div></dl>
          <p className="notice">Signals are informational until strategy validation and execution safeguards pass.</p>
        </article>
      </section>
      <section className="panel marketsPanel">
        <div className="panelHead"><div><span className="eyebrow">WATCHLIST</span><h2>XM instruments</h2></div><span className="pill muted">10 configured</span></div>
        <div className="marketList">{markets.map(([symbol,name])=><div className="marketRow" key={symbol}><div><b>{symbol}</b><small>{name}</small></div><span className="offline"><i className="dot amber"/> Waiting for feed</span><strong>—</strong></div>)}</div>
      </section>
      <footer><span>H1 EMA 50/200 · M15 EMA 50 close-cross · RSI 14</span><span>DEMO ONLY · EXECUTION DISABLED</span></footer>
    </section>
  </main>;
}
