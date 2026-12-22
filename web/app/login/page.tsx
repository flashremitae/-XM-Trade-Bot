import Link from "next/link";
import { redirect } from "next/navigation";
import AuthForm from "../auth-form";
import { createClient } from "@/lib/supabase/server";

export default async function LoginPage() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();

  // A valid existing session should never be asked to sign in again.
  if (user) redirect("/dashboard");

  return <main className="authPage"><div className="authCard"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><div className="eyebrow">SECURE ACCOUNT ACCESS</div><h1>Welcome back.</h1><p>Sign in to open your market analysis workspace.</p><AuthForm mode="login" /><Link className="backHome" href="/">← Back to website</Link></div></main>;
}
