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
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  if (!base) return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE" }, { status: 503 });

  try {
    const response = await fetch(`${base}/api/signals`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      headers: { "X-Web-Api-Token": webApiToken },
    });
    return NextResponse.json(await response.json(), {
      status: response.status,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE" }, { status: 503 });
  }
}
