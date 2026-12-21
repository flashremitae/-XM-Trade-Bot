import { NextRequest, NextResponse } from "next/server";
import { createClient as createSupabaseClient } from "@supabase/supabase-js";
import { getAccessContext, isSameOriginRequest } from "@/lib/access";

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ id: string }> },
) {
  if (!isSameOriginRequest(request)) return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });

  // Verify the real cookie-backed user session and server-side admin role first.
  const { user, isAdmin } = await getAccessContext();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  if (!isAdmin) return NextResponse.json({ error: "Administrator access required." }, { status: 403 });

  const { id } = await context.params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(id)) {
    return NextResponse.json({ error: "Invalid payment submission ID." }, { status: 400 });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  const input = body as { decision?: unknown; reason?: unknown };
  const decision = input.decision;
  const reason = typeof input.reason === "string" ? input.reason.trim() : null;
  if (decision !== "approve" && decision !== "reject") {
    return NextResponse.json({ error: "Decision must be approve or reject." }, { status: 400 });
  }
  if (reason && reason.length > 1000) {
    return NextResponse.json({ error: "Review reason is too long." }, { status: 400 });
  }

  // This privileged client is created only inside this server route. Never use
  // the service-role secret in a browser component or NEXT_PUBLIC_ variable.
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !serviceRoleKey) {
    return NextResponse.json({ error: "Server payment-review credentials are not configured." }, { status: 503 });
  }

  const adminClient = createSupabaseClient(url, serviceRoleKey, {
    auth: { autoRefreshToken: false, persistSession: false, detectSessionInUrl: false },
  });
  const { data, error } = await adminClient.rpc("admin_review_payment_server", {
    p_actor: user.id,
    p_submission_id: id,
    p_decision: decision,
    p_reason: reason,
  });

  if (error) return NextResponse.json({ error: "Unable to process this payment review. Check that the submission is pending and the database migration is applied." }, { status: 400 });
  return NextResponse.json({ result: data });
}
