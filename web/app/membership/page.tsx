import { redirect } from "next/navigation";
import Link from "next/link";
import { getAccessContext } from "@/lib/access";
import PaymentForm from "./payment-form";

export const dynamic = "force-dynamic";

export default async function MembershipPage() {
  const { supabase, user, isAdmin, hasActiveSubscription, subscription } = await getAccessContext();
  if (!user) redirect("/login");
  if (isAdmin) redirect("/admin");
  if (hasActiveSubscription) redirect("/dashboard");

  const [{ data: settings }, { data: submissions }] = await Promise.all([
    supabase.from("subscription_settings")
      .select("monthly_price, currency, payment_instructions")
      .eq("singleton", true)
      .maybeSingle(),
    supabase.from("payment_submissions")
      .select("id, payment_reference, monthly_price, currency, status, submitted_at, review_reason")
      .eq("user_id", user.id)
      .order("submitted_at", { ascending: false })
      .limit(10),
  ]);

  const pending = (submissions ?? []).some((item) => item.status === "pending");
  const configured = Boolean(settings?.monthly_price && settings.currency && settings.payment_instructions);
  const status = subscription?.status ?? "no active subscription";

  return (
    <main className="authPage">
      <div className="authCard" style={{ width: "min(100%, 620px)" }}>
        <Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link>
        <div className="eyebrow">MONTHLY MEMBERSHIP</div>
        <h1>Activate your workspace.</h1>
        <p>Your account is registered, but subscriber charts and signals remain locked until a payment is manually verified by the administrator.</p>
        <section style={{ margin: "24px 0", padding: 18, border: "1px solid rgba(255,255,255,.14)", borderRadius: 14 }}>
          <b>Account status: {status}</b>
          {subscription?.expires_at ? <p>Previous expiry: {new Date(subscription.expires_at).toLocaleString("en-GB", { timeZone: "UTC" })} UTC</p> : null}
          {settings && configured ? (
            <>
              <h2 style={{ marginTop: 18 }}>{settings.currency} {Number(settings.monthly_price).toFixed(2)} / month</h2>
              <p style={{ whiteSpace: "pre-wrap" }}>{settings.payment_instructions}</p>
            </>
          ) : (
            <p>Payment setup is not configured yet. Do not send money. The administrator must first publish the monthly price, currency and verified payment instructions.</p>
          )}
        </section>
        {pending ? <p className="authMessage">A payment reference is already awaiting administrator review. Please wait for the review result before submitting another.</p> : null}
        <PaymentForm enabled={configured && !pending} />
        <h2 style={{ marginTop: 26 }}>Payment history</h2>
        {(submissions ?? []).length ? (
          <ul>
            {(submissions ?? []).map((item) => (
              <li key={item.id} style={{ marginBottom: 10 }}>
                <b>{item.status.toUpperCase()}</b> · {item.payment_reference} · {item.currency} {Number(item.monthly_price).toFixed(2)} · {new Date(item.submitted_at).toLocaleDateString("en-GB")}
                {item.review_reason ? <p>{item.review_reason}</p> : null}
              </li>
            ))}
          </ul>
        ) : <p>No payment references submitted.</p>}
        <Link className="backHome" href="/">← Back to website</Link>
      </div>
    </main>
  );
}
