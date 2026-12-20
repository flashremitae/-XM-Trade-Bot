import { redirect } from "next/navigation";
import Link from "next/link";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function AdminPage() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: roleRow } = await supabase.from("app_roles").select("role").eq("user_id", user.id).maybeSingle();
  if (roleRow?.role !== "admin") redirect("/dashboard");

  return <main className="adminPage"><header className="dashboardHeader"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><Link href="/dashboard">← Back to charts</Link></header><section className="adminPanel"><div className="eyebrow">SINGLE ADMIN CONSOLE</div><h1>Administrator workspace</h1><p>Signed in as {user.email}. This account is recognised by the protected database role, not by editable profile metadata.</p><div className="adminGrid"><article><b>Indicator presets</b><p>Scalping and holding indicator defaults are centrally defined. Users cannot modify these values.</p></article><article><b>Chart timeframes</b><p>Users can select 1m, 3m, 5m, 15m, 30m, 1H, 2H, 4H, 8H and 24H.</p></article><article><b>Signal delivery</b><p>Telegram automation remains pending until a verified signal feed and bot credentials are configured securely.</p></article></div></section></main>;
}
