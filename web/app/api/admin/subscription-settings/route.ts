import { NextRequest, NextResponse } from "next/server";
import { getAccessContext, isSameOriginRequest } from "@/lib/access";

export async function PATCH(request: NextRequest) {
  if (!isSameOriginRequest(request)) return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  const { supabase, user, isAdmin } = await getAccessContext();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  if (!isAdmin) return NextResponse.json({ error: "Administrator access required." }, { status: 403 });

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  const input = body as { monthly_price?: unknown; currency?: unknown; payment_instructions?: unknown };
  const monthlyPrice = Number(input.monthly_price);
  const currency = typeof input.currency === "string" ? input.currency.trim().toUpperCase() : "";
  const paymentInstructions = typeof input.payment_instructions === "string" ? input.payment_instructions.trim() : "";

  if (!Number.isFinite(monthlyPrice) || monthlyPrice <= 0 || monthlyPrice > 1000000) {
    return NextResponse.json({ error: "Monthly price must be greater than zero." }, { status: 400 });
  }
  if (!/^[A-Z]{3}$/.test(currency)) {
    return NextResponse.json({ error: "Currency must be a three-letter ISO code." }, { status: 400 });
  }
  if (paymentInstructions.length < 10 || paymentInstructions.length > 2000) {
    return NextResponse.json({ error: "Payment instructions must be 10 to 2000 characters." }, { status: 400 });
  }

  const { data, error } = await supabase
    .from("subscription_settings")
    .update({
      monthly_price: monthlyPrice,
      currency,
      payment_instructions: paymentInstructions,
    })
    .eq("singleton", true)
    .select("monthly_price, currency, payment_instructions, updated_at")
    .single();

  if (error) return NextResponse.json({ error: "Unable to save subscription settings." }, { status: 503 });
  return NextResponse.json({ settings: data });
}
