const instruments = [
  ["GOLD", "Gold"], ["SILVER", "Silver"], ["BTCUSD", "Bitcoin / US Dollar"],
  ["ETHUSD", "Ethereum / US Dollar"], ["GER40Cash", "Germany 40 Cash"],
  ["US100Cash", "US 100 Cash"], ["US30Cash", "Wall Street 30 Cash"],
  ["US500Cash", "US 500 Cash"], ["NETH25Cash", "Netherlands 25 Cash"],
  ["OILCash", "WTI Oil Cash"],
];

const scalp = ["EMA 9 / 21 / 50", "RSI 7 / 14", "MACD 12, 26, 9", "Bollinger Bands", "ATR volatility filter", "VWAP when volume is reliable"];
const holding = ["EMA 20 / 50 / 100 / 200", "RSI 14 + MACD", "ADX trend strength", "ATR-based invalidation", "Fibonacci levels", "Support / resistance zones"];

export default function Home() {
  return (
    <main>
      <header className="siteHeader">
        <a className="wordmark" href="#home" aria-label="XM Trading Signals home">
          <span className="wordmarkIcon">XM<span>•</span></span>
          <span>TRADING <b>SIGNALS</b><small>MARKET INTELLIGENCE</small></span>
        </a>
        <nav className="siteNav" aria-label="Main navigation">
          <a href="#markets">Markets</a><a href="#analysis">Analysis</a><a href="#how">How it works</a><a href="#membership">Membership</a>
        </nav>
        <a className="headerCta" href="#subscriber-access">Subscriber access <span>↗</span></a>
      </header>

      <section className="hero" id="home">
        <div className="heroCopy">
          <div className="eyebrow"><i /> XM MARKET ANALYSIS PLATFORM</div>
          <h1>Trade with a plan.<br/><em>Not a guess.</em></h1>
          <p className="heroLead">A focused workspace for broker-sourced market charts, technical analysis and structured trade setups across ten XM instruments.</p>
          <div className="heroActions"><a className="primaryButton" href="#membership">Explore membership <span>→</span></a><a className="textButton" href="#analysis">Explore analysis <span>↓</span></a></div>
          <div className="heroFoot"><span><i className="greenDot" /> MARKET DATA STATUS IS VERIFIED LIVE</span><span>NO AUTOMATED ORDER EXECUTION</span></div>
        </div>
        <div className="heroVisual" aria-label="Illustrative market analysis interface preview">
          <div className="visualTop"><span><i className="greenDot"/> ANALYSIS WORKSPACE</span><span className="previewTag">PREVIEW</span></div>
          <div className="visualSymbol"><div><small>INSTRUMENT</small><b>GOLD <span>· XAUUSD</span></b></div><div className="visualTf">H1 <span>H4</span> D1</div></div>
          <div className="visualChart">
            <div className="chartGrid"/>
            <svg viewBox="0 0 560 240" role="img" aria-label="Illustrative non-live chart pattern">
              <defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#39a8ff" stopOpacity=".25"/><stop offset="1" stopColor="#39a8ff" stopOpacity="0"/></linearGradient></defs>
              <path d="M0 184 L25 168 47 176 70 145 95 158 120 126 145 140 169 105 194 120 219 91 244 104 269 76 294 96 319 68 344 83 369 52 394 72 419 40 444 57 469 28 494 43 520 18 560 30 L560 240 L0 240Z" fill="url(#area)"/>
              <path d="M0 184 L25 168 47 176 70 145 95 158 120 126 145 140 169 105 194 120 219 91 244 104 269 76 294 96 319 68 344 83 369 52 394 72 419 40 444 57 469 28 494 43 520 18 560 30" fill="none" stroke="#55b5ff" strokeWidth="2.5"/>
              <path d="M0 204 C90 185 120 183 190 150 S310 122 370 100 470 82 560 55" fill="none" stroke="#f0b85b" strokeWidth="2" strokeDasharray="6 5"/>
              <path d="M0 218 C110 209 180 191 250 169 S400 137 560 110" fill="none" stroke="#a78bfa" strokeWidth="2" strokeDasharray="3 5"/>
            </svg>
            <div className="chartWatermark">ILLUSTRATIVE PREVIEW · NOT LIVE PRICES</div>
          </div>
          <div className="visualLegend"><span><i className="legendBlue"/> PRICE STRUCTURE</span><span><i className="legendGold"/> EMA TREND</span><span><i className="legendPurple"/> MOMENTUM</span></div>
          <div className="visualBottom"><div><small>SETUP DIRECTION</small><b>WAIT FOR CONFIRMATION</b></div><div><small>RISK PLAN</small><b>ENTRY · STOP · TARGETS</b></div></div>
        </div>
      </section>

      <section className="trustStrip"><div><b>10</b><span>XM instruments</span></div><div><b>2</b><span>Analysis styles</span></div><div><b>6</b><span>Timeframes planned</span></div><div><b>24/7</b><span>Subscriber access</span></div></section>

      <section className="section marketsSection" id="markets">
        <div className="sectionIntro"><div className="eyebrow">MARKET COVERAGE</div><h2>One workspace.<br/><em>Ten markets.</em></h2><p>Monitor a focused list of metals, digital assets, indices and energy markets from the XM MT5 feed.</p></div>
        <div className="instrumentGrid">{instruments.map(([symbol, name], index) => <article className="instrumentCard" key={symbol}><span className="instrumentIndex">{String(index + 1).padStart(2, "0")}</span><div><b>{symbol}</b><small>{name}</small></div><span className="instrumentArrow">↗</span></article>)}</div>
      </section>

      <section className="analysisSection" id="analysis">
        <div className="sectionHeading"><div className="eyebrow">TWO WAYS TO READ THE MARKET</div><h2>Built for the pace<br/>of your strategy.</h2><p>Separate analysis spaces keep short-term setups distinct from higher-timeframe trade ideas.</p></div>
        <div className="analysisCards">
          <article className="analysisCard scalpCard"><div className="cardNumber">01 / INTRADAY</div><div className="analysisGlyph">⌁</div><h3>Scalping</h3><p>Short-horizon market structure, momentum and volatility checks to help identify potential intraday opportunities.</p><div className="timeframes"><span>M1</span><span>M5</span><span>M15</span><small>H1 CONTEXT</small></div><ul>{scalp.map(x => <li key={x}>{x}</li>)}</ul></article>
          <article className="analysisCard holdCard"><div className="cardNumber">02 / MULTI-SESSION</div><div className="analysisGlyph">↗</div><h3>Holding analysis</h3><p>Higher-timeframe trend, structure and risk planning for setups that may develop over multiple sessions.</p><div className="timeframes"><span>M15</span><span>H1</span><span>H4</span><span>D1</span></div><ul>{holding.map(x => <li key={x}>{x}</li>)}</ul></article>
        </div>
      </section>

      <section className="processSection" id="how">
        <div className="sectionHeading"><div className="eyebrow">A CLEAR SIGNAL LIFECYCLE</div><h2>From market context<br/>to a defined plan.</h2></div>
        <div className="processSteps">
          <article><span>01</span><h3>Read the setup</h3><p>Review direction, timeframe, indicator evidence and market conditions.</p></article>
          <article><span>02</span><h3>Plan the risk</h3><p>See the entry zone, invalidation level, stop and staged target levels.</p></article>
          <article><span>03</span><h3>Track the update</h3><p>Follow signal status changes and opt-in Telegram notifications.</p></article>
        </div>
        <p className="signalNote">A signal trigger means a market-price condition was observed. It does not mean an order was placed. Outcomes are theoretical unless separately reconciled with broker records.</p>
      </section>

      <section className="membershipSection" id="membership">
        <div className="membershipCopy"><div className="eyebrow">MONTHLY MEMBERSHIP</div><h2>Unlock the full<br/><em>analysis workspace.</em></h2><p>Membership is monthly and activated after manual payment verification by an administrator. Pricing and payment instructions will be published here once configured.</p><a className="primaryButton" href="#subscriber-access">Membership information <span>→</span></a></div>
        <div className="membershipFeatures"><div><span>01</span><b>Full subscriber dashboard</b><small>Charts, watchlists and instrument workspaces.</small></div><div><span>02</span><b>Scalping + holding analysis</b><small>Separate indicator presets and signal views.</small></div><div><span>03</span><b>Structured trade plans</b><small>Entry, invalidation, stop and target levels.</small></div><div><span>04</span><b>Telegram alerts</b><small>Opt-in updates for verified subscribers.</small></div></div>
      </section>

      <section className="accessSection" id="subscriber-access"><div><div className="eyebrow">SUBSCRIBER ACCESS</div><h2>Your workspace starts<br/>with an approved membership.</h2><p>Account registration, secure sign-in and payment submission will be enabled after the authentication and subscription service is connected. No payment details are being collected on this preview site.</p></div><div className="accessStatus"><span className="statusBadge"><i className="amberDot"/> SETUP IN PROGRESS</span><b>Monthly access · Manual approval</b><small>Public pages are available. Subscriber charts and signals remain protected until account access is implemented and verified.</small></div></section>

      <footer className="siteFooter"><a className="wordmark" href="#home"><span className="wordmarkIcon">XM<span>•</span></span><span>TRADING <b>SIGNALS</b><small>MARKET INTELLIGENCE</small></span></a><p>Market analysis only. Trading involves substantial risk. No signal or indicator guarantees results. This platform does not place, modify or close broker orders.</p><span>© {new Date().getFullYear()} XM Trading Signals</span></footer>
    </main>
  );
}
