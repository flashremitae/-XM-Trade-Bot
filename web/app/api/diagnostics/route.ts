import { NextResponse } from "next/server";
import { getAccessContext } from "@/lib/access";

export const dynamic = "force-dynamic";

export async function GET() {
  const access = await getAccessContext();
  if (!access.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  if (!access.isAdmin) return NextResponse.json({ error: "Administrator access is required." }, { status: 403 });

  const token = process.env.WEB_API_TOKEN?.trim();
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  if (!token || !base) {
    return NextResponse.json({ error: "Market-data diagnostics are not configured." }, { status: 503 });
  }

  try {
    const response = await fetch(`${base}/api/diagnostics`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      headers: { "X-Web-Api-Token": token },
    });
    if (!response.ok) {
      return NextResponse.json({ error: "The central MT5 diagnostics endpoint could not be reached." }, { status: response.status });
    }
    const payload = await response.json();
    return NextResponse.json(payload, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ error: "The central market-data service is unavailable." }, { status: 503 });
  }
}
