import { redirect } from "next/navigation";
import Link from "next/link";
import { getAccessContext } from "@/lib/access";
import SubscriptionManagement from "./subscription-management";

export const dynamic = "force-dynamic";

export default async function AdminPage() {
  const { supabase, user, isAdmin } = await getAccessContext();
  if (!user) redirect("/login");
  if (!isAdmin) redirect("/membership");

  const [{ data: settings }, { data: submissions }, { data: auditLogs }] = await Promise.all([
    supabase.from("subscription_settings")
      .select("monthly_price, currency, payment_instructions")
      .eq("singleton", true)
      .maybeSingle(),
    supabase.from("payment_submissions")
      .select("id, user_id, payment_reference, payment_note, monthly_price, currency, submitted_at")
      .eq("status", "pending")
      .order("submitted_at", { ascending: true })
      .limit(100),
    supabase.from("admin_audit_logs")
      .select("id, event_type, target_user_id, details, created_at")
      .order("created_at", { ascending: false })
      .limit(25),
  ]);

  return (
    <main className="adminPage">
      <header className="dashboardHeader">
        <Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link>
        <Link href="/dashboard">← Back to charts</Link>
      </header>
      <section className="adminPanel">
        <div className="eyebrow">SINGLE ADMIN CONSOLE</div>
        <h1>Administrator workspace</h1>
        <p>Signed in as {user.email}. Administrator access is granted only by the protected database role.</p>
        <div className="adminGrid">
          <article><b>Indicator presets</b><p>Scalping and holding indicator defaults remain centrally defined.</p></article>
          <article><b>Chart access</b><p>Administrators can access the chart workspace without purchasing a subscription. Regular accounts require an active monthly subscription.</p></article>
          <article><b>Execution safety</b><p>Market analysis only. Broker order execution remains disabled.</p></article>
        </div>
        <SubscriptionManagement settings={settings ?? null} submissions={submissions ?? []} auditLogs={auditLogs ?? []} />
      </section>
    </main>
  );
}
