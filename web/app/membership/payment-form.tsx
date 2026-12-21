"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

export default function PaymentForm({ enabled }: { enabled: boolean }) {
  const router = useRouter();
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch("/api/payment-submissions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ payment_reference: reference, payment_note: note }),
      });
      const result = await response.json();
      if (!response.ok) {
        setMessage(result.error ?? "Unable to submit payment reference.");
      } else {
        setMessage("Payment reference submitted. Access remains locked until the administrator verifies payment.");
        setReference("");
        setNote("");
        router.refresh();
      }
    } catch {
      setMessage("Network error. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="authForm" onSubmit={submit}>
      <label>Payment reference
        <input value={reference} onChange={(event) => setReference(event.target.value)} minLength={4} maxLength={120} required disabled={!enabled || busy} />
      </label>
      <label>Optional note
        <textarea value={note} onChange={(event) => setNote(event.target.value)} maxLength={1000} disabled={!enabled || busy} rows={3} />
      </label>
      <button className="primaryButton authSubmit" disabled={!enabled || busy}>
        {busy ? "Submitting…" : "Submit payment reference"} <span>→</span>
      </button>
      {message ? <p className="authMessage" role="status">{message}</p> : null}
    </form>
  );
}
