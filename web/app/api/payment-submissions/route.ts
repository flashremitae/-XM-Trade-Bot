import { NextRequest, NextResponse } from "next/server";
import { getAccessContext, isSameOriginRequest } from "@/lib/access";

export async function GET() {
  const { supabase, user } = await getAccessContext();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data, error } = await supabase
    .from("payment_submissions")
    .select("id, payment_reference, payment_note, monthly_price, currency, status, submitted_at, reviewed_at, review_reason")
    .eq("user_id", user.id)
    .order("submitted_at", { ascending: false })
    .limit(20);

  if (error) return NextResponse.json({ error: "Unable to load payment submissions." }, { status: 503 });
  return NextResponse.json({ submissions: data ?? [] }, { headers: { "Cache-Control": "no-store" } });
}

export async function POST(request: NextRequest) {
  if (!isSameOriginRequest(request)) return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  const { supabase, user, isAdmin } = await getAccessContext();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  if (isAdmin) return NextResponse.json({ error: "Administrator accounts do not require a paid subscription." }, { status: 403 });

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  const input = body as { payment_reference?: unknown; payment_note?: unknown };
  const paymentReference = typeof input.payment_reference === "string" ? input.payment_reference.trim() : "";
  const paymentNote = typeof input.payment_note === "string" ? input.payment_note.trim() : "";

  if (paymentReference.length < 4 || paymentReference.length > 120) {
    return NextResponse.json({ error: "Enter a payment reference between 4 and 120 characters." }, { status: 400 });
  }
  if (paymentNote.length > 1000) {
    return NextResponse.json({ error: "Payment note is too long." }, { status: 400 });
  }

  const { data: settings, error: settingsError } = await supabase
    .from("subscription_settings")
    .select("monthly_price, currency, payment_instructions")
    .eq("singleton", true)
    .maybeSingle();

  if (settingsError || !settings?.monthly_price || !settings.currency || !settings.payment_instructions) {
    return NextResponse.json({ error: "Subscription payment instructions are not configured. Do not send payment yet." }, { status: 409 });
  }

  const { data: existingPending } = await supabase
    .from("payment_submissions")
    .select("id")
    .eq("user_id", user.id)
    .eq("status", "pending")
    .limit(1);

  if (existingPending?.length) {
    return NextResponse.json({ error: "You already have a payment submission awaiting review." }, { status: 409 });
  }

  const { data, error } = await supabase
    .from("payment_submissions")
    .insert({
      user_id: user.id,
      payment_reference: paymentReference,
      payment_note: paymentNote || null,
    })
    .select("id, status, submitted_at")
    .single();

  if (error) {
    if (error.code === "23505") {
      return NextResponse.json({ error: "This payment reference has already been submitted." }, { status: 409 });
    }
    return NextResponse.json({ error: "Unable to submit payment reference." }, { status: 503 });
  }

  return NextResponse.json({ submission: data }, { status: 201 });
}
