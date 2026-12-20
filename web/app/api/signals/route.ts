import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

export async function GET() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  const base = process.env.XM_BOT_API_URL?.replace(/\/$/, "");
  if (!base) return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE" });
  try {
    const response = await fetch(`${base}/api/signals`, { cache: "no-store", signal: AbortSignal.timeout(8000) });
    return NextResponse.json(await response.json(), { status: response.status, headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ signals: [], status: "DATA_UNAVAILABLE" }, { status: 503 });
  }
}
