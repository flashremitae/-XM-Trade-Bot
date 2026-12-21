import Link from "next/link";
import AuthForm from "../auth-form";

export default function RegisterPage() {
  return <main className="authPage"><div className="authCard"><Link className="authBrand" href="/">XM <span>TRADING SIGNALS</span></Link><div className="eyebrow">CREATE YOUR ACCOUNT</div><h1>Start your workspace.</h1><p>Create your account first. Full charts and signals require an active monthly subscription after administrator payment verification.</p><AuthForm mode="register" /><Link className="backHome" href="/">← Back to website</Link></div></main>;
}
