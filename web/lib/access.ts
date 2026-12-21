import { createClient } from "@/lib/supabase/server";

export async function getAccessContext() {
  const supabase = await createClient();
  const { data: { user }, error: authError } = await supabase.auth.getUser();

  if (authError || !user) {
    return { supabase, user: null, isAdmin: false, hasActiveSubscription: false, subscription: null };
  }

  const { data: roleRow } = await supabase.from("app_roles").select("role").eq("user_id", user.id).maybeSingle();
  const isAdmin = roleRow?.role === "admin";

  const { data: subscription } = await supabase.from("subscriptions")
    .select("status, starts_at, expires_at")
    .eq("user_id", user.id)
    .maybeSingle();

  const now = Date.now();
  const startsAt = subscription?.starts_at ? Date.parse(subscription.starts_at) : Number.POSITIVE_INFINITY;
  const expiresAt = subscription?.expires_at ? Date.parse(subscription.expires_at) : 0;
  const hasActiveSubscription = subscription?.status === "active"
    && Number.isFinite(startsAt) && startsAt <= now
    && Number.isFinite(expiresAt) && expiresAt > now;

  return { supabase, user, isAdmin, hasActiveSubscription, subscription };
}

export function isSameOriginRequest(request: Request) {
  const origin = request.headers.get("origin");
  if (!origin) return false;

  try {
    return new URL(origin).origin === new URL(request.url).origin;
  } catch {
    return false;
  }
}
