import { NextRequest, NextResponse } from "next/server";
import { getAccessContext } from "@/lib/access";

const TIMEFRAMES = new Set(["M1","M3","M5","M15","M30","H1","H2","H4","H8","D1"]);
const SYMBOLS = new Set(["GOLD","SILVER","BTCUSD","ETHUSD","GER40Cash","US100Cash","US30Cash","US500Cash","NETH25Cash","OILCash"]);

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

  const webApiToken = process.env.WEB_API_TOKEN?.trim();
  if (!webApiToken) return NextResponse.json({ error: "Subscriber API access is not configured." }, { status: 503 });
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  if (!base) return NextResponse.json({ status: "DATA_UNAVAILABLE", reason: "XM market-data API is not configured." }, { status: 503 });

  try {
    const response = await fetch(
      `${base}/api/chart/${encodeURIComponent(symbol)}?timeframe=${timeframe}`,
      { cache: "no-store", signal: AbortSignal.timeout(8000), headers: { "X-Web-Api-Token": webApiToken } },
    );
    const payload = await response.json();
    return NextResponse.json(payload, {
      status: response.status,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ status: "DATA_UNAVAILABLE", reason: "XM market-data service is unreachable." }, { status: 503 });
  }
}
