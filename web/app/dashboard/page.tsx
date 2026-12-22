import { redirect } from "next/navigation";
import Link from "next/link";
import { getAccessContext } from "@/lib/access";
import ChartWorkspace from "./chart-workspace";
import AdminChartWorkspace from "./admin-chart-workspace";
import { signOut } from "./actions";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const { user, isAdmin, hasActiveSubscription } = await getAccessContext();
  if (!user) redirect("/login");
  if (!isAdmin && !hasActiveSubscription) redirect("/membership");

  return <main className="dashboardPage">
    <header className="dashboardHeader"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><div className="dashboardAccount"><span>{user.email}</span>{isAdmin ? <><b>ADMIN</b><Link href="/admin">Admin console</Link></> : <b>ACTIVE SUBSCRIBER</b>}<form action={signOut}><button type="submit">Sign out</button></form></div></header>
    {isAdmin ? <AdminChartWorkspace userEmail={user.email ?? "Signed-in user"} isAdmin={true} /> : <ChartWorkspace userEmail={user.email ?? "Signed-in user"} isAdmin={false} />}
  </main>;
}
