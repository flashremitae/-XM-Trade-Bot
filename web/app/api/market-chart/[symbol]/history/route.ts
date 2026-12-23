import { NextRequest, NextResponse } from "next/server";
import { getAccessContext } from "@/lib/access";

const SYMBOLS = new Set(["GOLD","SILVER","BTCUSD","ETHUSD","GER40Cash","US100Cash","US30Cash"]);
const TIMEFRAMES = new Set(["M1","M3","M5","M15","M30","H1","H2","H4","H8","D1"]);

export async function GET(request: NextRequest, context: { params: Promise<{ symbol: string }> }) {
  const access = await getAccessContext();
  if (!access.user) return NextResponse.json({ status: "UNAUTHORIZED" }, { status: 401 });
  if (!access.isAdmin && !access.hasActiveSubscription) {
    return NextResponse.json({ status: "SUBSCRIPTION_REQUIRED" }, { status: 403 });
  }

  const { symbol } = await context.params;
  const timeframe = request.nextUrl.searchParams.get("timeframe") ?? "M15";
  const before = request.nextUrl.searchParams.get("before");
  if (!SYMBOLS.has(symbol) || !TIMEFRAMES.has(timeframe) || !before || !Number.isFinite(Date.parse(before))) {
    return NextResponse.json({ status: "INVALID_REQUEST", reason: "Valid symbol, timeframe and before timestamp are required." }, { status: 400 });
  }

  const token = process.env.WEB_API_TOKEN?.trim();
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  if (!token || !base) {
    return NextResponse.json({ status: "HISTORY_UNAVAILABLE", reason: "Historical XM data service is not configured." }, { status: 503 });
  }

  try {
    const url = new URL(`${base}/api/chart/${encodeURIComponent(symbol)}/history`);
    url.searchParams.set("timeframe", timeframe);
    url.searchParams.set("before", new Date(before).toISOString());
    url.searchParams.set("limit", "200");
    const response = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(10000),
      headers: { "X-Web-Api-Token": token },
    });
    const payload = await response.json();
    return NextResponse.json(payload, {
      status: response.status,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ status: "HISTORY_UNAVAILABLE", reason: "Could not retrieve stored XM candle history." }, { status: 503 });
  }
}
