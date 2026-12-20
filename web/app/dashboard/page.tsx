import { redirect } from "next/navigation";
import Link from "next/link";
import { createClient } from "@/lib/supabase/server";
import ChartWorkspace from "./chart-workspace";
import { signOut } from "./actions";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const supabase = await createClient();
  const { data: { user }, error } = await supabase.auth.getUser();
  if (error || !user) redirect("/login");

  const { data: roleRow } = await supabase.from("app_roles").select("role").eq("user_id", user.id).maybeSingle();
  const isAdmin = roleRow?.role === "admin";

  return <main className="dashboardPage">
    <header className="dashboardHeader"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><div className="dashboardAccount"><span>{user.email}</span>{isAdmin ? <><b>ADMIN</b><Link href="/admin">Admin console</Link></> : <b>USER</b>}<form action={signOut}><button type="submit">Sign out</button></form></div></header>
    <ChartWorkspace userEmail={user.email ?? "Signed-in user"} isAdmin={isAdmin} />
  </main>;
}
