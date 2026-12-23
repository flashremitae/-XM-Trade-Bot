import { NextRequest, NextResponse } from "next/server";
import { getAccessContext } from "@/lib/access";
import { fetchBiQuoteChart } from "@/lib/biquote";

const TIMEFRAMES = new Set(["M1","M3","M5","M15","M30","H1","H2","H4","H8","D1"]);
const SYMBOLS = new Set(["GOLD","SILVER","BTCUSD","ETHUSD","GER40Cash","US100Cash","US30Cash"]);

function referenceOnly(payload: Record<string, unknown>) {
  return {
    ...payload,
    status: "REFERENCE_ONLY",
    trend: "UNKNOWN",
    pivots: null,
    fibonacci: null,
    signals_enabled_for_source: false,
    reason: "Central XM MT5 feed is unavailable. Reference candles are shown without strategy indicators or trade levels.",
  };
}

export async function GET(request: NextRequest, context: { params: Promise<{ symbol: string }> }) {
  const access = await getAccessContext();
  if (!access.user) return NextResponse.json({ status: "UNAUTHORIZED" }, { status: 401 });
  if (!access.isAdmin && !access.hasActiveSubscription) {
    return NextResponse.json({ status: "SUBSCRIPTION_REQUIRED" }, { status: 403 });
  }

  const { symbol } = await context.params;
  const timeframe = request.nextUrl.searchParams.get("timeframe") ?? "M15";
  if (!SYMBOLS.has(symbol) || !TIMEFRAMES.has(timeframe)) {
    return NextResponse.json({ status: "DATA_UNAVAILABLE", reason: "Unsupported instrument or timeframe." }, { status: 400 });
  }

  const includeHistory = access.isAdmin && request.nextUrl.searchParams.get("history") === "1";
  const webApiToken = process.env.WEB_API_TOKEN?.trim();
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  let backendPayload: unknown = null;
  let backendStatus = 503;

  // Prefer verified XM data when the Render service is awake. A short timeout
  // prevents a sleeping free Render instance from blocking chart display.
  if (webApiToken && base) {
    try {
      const response = await fetch(
        `${base}/api/chart/${encodeURIComponent(symbol)}?timeframe=${timeframe}${includeHistory ? "&include_history=true" : ""}`,
        {
          cache: "no-store",
          signal: AbortSignal.timeout(3000),
          headers: { "X-Web-Api-Token": webApiToken },
        },
      );
      backendStatus = response.status;
      backendPayload = await response.json();
      if (response.ok && backendPayload && typeof backendPayload === "object") {
        const payload = backendPayload as { status?: string; source?: string; candles?: unknown[] };
        const hasCandles = Array.isArray(payload.candles) && payload.candles.length > 0;
        const isBiQuote = payload.source?.startsWith("BiQuote") === true;
        const isFreshXm = (payload.status === "CONNECTED" || payload.status === "PARTIAL_DATA") && !isBiQuote;
        const isHistoricalAdminData = includeHistory && payload.status === "HISTORICAL_DATA" && !isBiQuote;
        if (hasCandles && (isFreshXm || isBiQuote || isHistoricalAdminData)) {
          return NextResponse.json(isBiQuote ? referenceOnly(payload as Record<string, unknown>) : payload, {
            headers: { "Cache-Control": "no-store" },
          });
        }
      }
    } catch {
      // Render may be asleep on its free plan. Continue with direct reference data.
    }
  }

  // Vercel fetches BiQuote directly if Render is asleep or has no fresh XM feed.
  // This keeps charts available without a PC, VPS, or always-on Render worker.
  const referenceData = await fetchBiQuoteChart(symbol, timeframe);
  if (referenceData) {
    return NextResponse.json(referenceOnly(referenceData), {
      headers: { "Cache-Control": "no-store" },
    });
  }

  if (backendPayload && typeof backendPayload === "object") {
    const payload = backendPayload as Record<string, unknown>;
    const hasCandles = Array.isArray(payload.candles) && payload.candles.length > 0;
    const isHistoricalAdminData = includeHistory && payload.status === "HISTORICAL_DATA";
    const safePayload = isHistoricalAdminData
      ? payload
      : hasCandles
        ? referenceOnly(payload)
        : { ...payload, status: "DATA_UNAVAILABLE", trend: "UNKNOWN", pivots: null, fibonacci: null, signals_enabled_for_source: false };
    return NextResponse.json(safePayload, {
      status: backendStatus >= 400 ? backendStatus : 200,
      headers: { "Cache-Control": "no-store" },
    });
  }

  return NextResponse.json(
    { status: "DATA_UNAVAILABLE", reason: "XM and BiQuote market-data sources are currently unavailable." },
    { status: 503, headers: { "Cache-Control": "no-store" } },
  );
}
