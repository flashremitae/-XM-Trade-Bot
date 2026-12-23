"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type Settings = { monthly_price: number | null; currency: string | null; payment_instructions: string | null };
type Submission = { id: string; user_id: string; payment_reference: string; payment_note: string | null; monthly_price: number; currency: string; submitted_at: string };
type AuditLog = { id: number; event_type: string; target_user_id: string | null; details: Record<string, unknown>; created_at: string };

export default function SubscriptionManagement({ settings, submissions, auditLogs }: { settings: Settings | null; submissions: Submission[]; auditLogs: AuditLog[] }) {
  const router = useRouter();
  const [price, setPrice] = useState(settings?.monthly_price?.toString() ?? "250");
  const [currency, setCurrency] = useState(settings?.currency ?? "AED");
  const [instructions, setInstructions] = useState(settings?.payment_instructions ?? "Payment method: BOTIM Pay\nBOTIM Pay number: +971 56 510 7701\nPay AED 250 for one month of DXB Signals. Submit your payment confirmation for administrator verification. Subscription activation happens only after payment approval.");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;

    const parsedPrice = Number(price);
    const normalizedCurrency = currency.trim().toUpperCase();
    const normalizedInstructions = instructions.trim();
    if (!Number.isFinite(parsedPrice) || parsedPrice <= 0) {
      setMessage("Enter a monthly price greater than zero.");
      return;
    }
    if (!/^[A-Z]{3}$/.test(normalizedCurrency)) {
      setMessage("Enter a valid three-letter currency code, such as AED.");
      return;
    }
    if (normalizedInstructions.length < 10 || normalizedInstructions.length > 2000) {
      setMessage("Payment instructions must be between 10 and 2000 characters.");
      return;
    }

    setBusy(true);
    setMessage("");
    try {
      const response = await fetch("/api/admin/subscription-settings", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ monthly_price: parsedPrice, currency: normalizedCurrency, payment_instructions: normalizedInstructions }),
      });
      const result = await response.json();
      setMessage(response.ok ? "Subscription settings saved." : result.error ?? "Unable to save settings.");
      if (response.ok) router.refresh();
    } catch {
      setMessage("Network error while saving settings.");
    } finally {
      setBusy(false);
    }
  }

  async function review(id: string, decision: "approve" | "reject") {
    const reason = decision === "reject" ? (window.prompt("Reason for rejection (optional):") ?? "") : "";
    if (decision === "reject" && !window.confirm("Reject this payment submission?")) return;
    if (decision === "approve" && !window.confirm("Approve this payment and activate/extend one monthly subscription? Only proceed after independently verifying the payment outside this platform.")) return;

    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`/api/admin/payments/${id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, reason }),
      });
      const result = await response.json();
      setMessage(response.ok ? `Payment ${decision}d successfully.` : result.error ?? "Unable to review payment.");
      if (response.ok) router.refresh();
    } catch {
      setMessage("Network error while reviewing payment.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="adminGrid" style={{ marginTop: 24 }}>
      <article style={{ gridColumn: "1 / -1" }}>
        <b>Monthly subscription settings</b>
        <p>Set the verified monthly price and payment instructions. Payment submission stays disabled until all fields are configured.</p>
        <form className="authForm" noValidate onSubmit={saveSettings}>
          <label>Monthly price<input type="number" min="0.01" step="0.01" value={price} onChange={(event) => setPrice(event.target.value)} required /></label>
          <label>Currency (three-letter code)<input value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())} minLength={3} maxLength={3} required /></label>
          <label>Payment instructions<textarea value={instructions} onChange={(event) => setInstructions(event.target.value)} minLength={10} maxLength={2000} rows={4} required /></label>
          <button type="submit" className="primaryButton authSubmit" disabled={busy} aria-live="polite">{busy ? "Saving…" : "Save subscription settings"}</button>
        </form>
      </article>
      <article style={{ gridColumn: "1 / -1" }}>
        <b>Pending payment reviews ({submissions.length})</b>
        <p>Verify each payment independently using your bank or payment provider before approving. Approval activates one calendar month or extends a currently active subscription.</p>
        {submissions.length ? submissions.map((item) => (
          <div key={item.id} style={{ borderTop: "1px solid rgba(255,255,255,.12)", padding: "14px 0" }}>
            <p><b>Reference:</b> {item.payment_reference}</p>
            <p><b>Submitted price:</b> {item.currency} {Number(item.monthly_price).toFixed(2)} / month</p>
            <p><b>User ID:</b> {item.user_id}</p>
            {item.payment_note ? <p><b>Note:</b> {item.payment_note}</p> : null}
            <p><small>Submitted: {new Date(item.submitted_at).toLocaleString()}</small></p>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <button type="button" disabled={busy} onClick={() => void review(item.id, "approve")}>Approve after verification</button>
              <button type="button" disabled={busy} onClick={() => void review(item.id, "reject")}>Reject</button>
            </div>
          </div>
        )) : <p>No pending payment submissions.</p>}
      </article>
      <article style={{ gridColumn: "1 / -1" }}>
        <b>Administrator audit history</b>
        <p>Recent subscription-setting and payment-review actions.</p>
        {auditLogs.length ? auditLogs.map((item) => (
          <div key={item.id} style={{ borderTop: "1px solid rgba(255,255,255,.12)", padding: "10px 0" }}>
            <p><b>{item.event_type}</b> · {new Date(item.created_at).toLocaleString()}</p>
            {item.target_user_id ? <p><small>Target user: {item.target_user_id}</small></p> : null}
            <p><small>{JSON.stringify(item.details)}</small></p>
          </div>
        )) : <p>No administrator actions recorded yet.</p>}
      </article>
      {message ? <p role="status" style={{ gridColumn: "1 / -1" }}>{message}</p> : null}
    </div>
  );
}
