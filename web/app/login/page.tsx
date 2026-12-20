import Link from "next/link";
import AuthForm from "../auth-form";

export default function LoginPage() {
  return <main className="authPage"><div className="authCard"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><div className="eyebrow">SECURE ACCOUNT ACCESS</div><h1>Welcome back.</h1><p>Sign in to open your market analysis workspace.</p><AuthForm mode="login" /><Link className="backHome" href="/">← Back to website</Link></div></main>;
}
