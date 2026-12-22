import { NextResponse } from "next/server";
import { getAccessContext } from "@/lib/access";

export async function GET() {
  const access = await getAccessContext();
  if (!access.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  if (!access.isAdmin && !access.hasActiveSubscription) {
    return NextResponse.json({ error: "An active subscription is required.", code: "SUBSCRIPTION_REQUIRED" }, { status: 403 });
  }

  const webApiToken = process.env.WEB_API_TOKEN?.trim();
  if (!webApiToken) return NextResponse.json({ error: "Subscriber API access is not configured." }, { status: 503 });
  const base = process.env.XM_BOT_API_URL?.replace(/\\/$/, "");
  if (!base) return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE" }, { status: 503 });

  try {
    const headers = { "X-Web-Api-Token": webApiToken };
    const [healthResponse, marketsResponse, signalsResponse] = await Promise.all([
      fetch(`${base}/health`, { cache: "no-store", signal: AbortSignal.timeout(5000) }),
      fetch(`${base}/api/markets`, { cache: "no-store", signal: AbortSignal.timeout(5000), headers }),
      fetch(`${base}/api/signals`, { cache: "no-store", signal: AbortSignal.timeout(8000), headers }),
    ]);
    if (!healthResponse.ok || !marketsResponse.ok || !signalsResponse.ok) {
      return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE", reason: "Central market-data status could not be verified." }, { status: 503 });
    }

    const [health, markets, payload] = await Promise.all([
      healthResponse.json(),
      marketsResponse.json(),
      signalsResponse.json(),
    ]);
    const marketBySymbol = new Map(
      (Array.isArray(markets) ? markets : []).map((market: { symbol: string; status: string }) => [market.symbol, market.status]),
    );
    const centralConnected = health?.mt5_connected === true;
    const sourceSignals = Array.isArray(payload?.signals) ? payload.signals : [];

    if (!centralConnected) {
      return NextResponse.json({
        ...payload,
        status: "PAUSED",
        reason: "Signals are paused because the central MT5 bridge is disconnected or its market data is stale.",
        signals: [],
        order_execution_enabled: false,
      }, { headers: { "Cache-Control": "no-store" } });
    }

    const gatedSignals = sourceSignals.map((signal: Record<string, unknown>) => {
      if (marketBySymbol.get(String(signal.symbol)) === "connected") return signal;
      return {
        ...signal,
        status: "DATA_UNAVAILABLE",
        direction: null,
        trend: "UNKNOWN",
        entry: null,
        stop_loss: null,
        take_profits: [],
        risk_reward: [],
        telegram_eligible: false,
        reason: "This instrument's central MT5 quote is disconnected or stale.",
      };
    });

    return NextResponse.json({ ...payload, status: "ACTIVE", signals: gatedSignals }, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE", reason: "Central market-data status is unavailable." }, { status: 503 });
  }
}
