"use client";

import { useEffect, useState } from "react";

export default function SplashScreen() {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const timeout = window.setTimeout(() => setVisible(false), 850);
    return () => window.clearTimeout(timeout);
  }, []);

  if (!visible) return null;

  return (
    <div className="dxbSplash" role="status" aria-label="DXB Signals loading">
      <div className="dxbSplashMark">DXB<span>•</span></div>
      <div className="dxbSplashName">DXB SIGNALS</div>
      <div className="dxbSplashLine" />
      <div className="dxbSplashCaption">MARKET INTELLIGENCE</div>
    </div>
  );
}
