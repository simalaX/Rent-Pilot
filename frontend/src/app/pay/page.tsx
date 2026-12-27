"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/config";
import { formatMoney } from "@/lib/money";
import type { PublicInvoice } from "@/lib/types";
import { Card, Notice } from "@/components/ui";

const STATUS_TEXT: Record<string, string> = {
  sent: "Awaiting payment",
  partially_paid: "Part paid",
  paid: "Paid in full",
  void: "Cancelled",
};

const INVALID_LINK = "This payment link is invalid or has expired. Ask your landlord for a new one.";

export default function PayPage() {
  const [invoice, setInvoice] = useState<PublicInvoice | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("t");
    if (!token) {
      setError(INVALID_LINK);
      setLoading(false);
      return;
    }

    // Sent without cookies or a referrer, and the token travels in the body rather than the URL.
    fetch(`${API_URL}/api/v1/public/invoices/lookup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
      credentials: "omit",
      cache: "no-store",
      referrerPolicy: "no-referrer",
    })
      .then(async (res) => {
        if (res.status === 404) {
          setError(INVALID_LINK);
          return;
        }
        if (!res.ok) {
          setError("We could not load this invoice. Please try again later.");
          return;
        }
        setInvoice((await res.json()) as PublicInvoice);
        // Remove the token from the address bar and the current history entry.
        window.history.replaceState(null, "", window.location.pathname);
      })
      .catch(() => setError("We could not reach RentPilot. Check your connection and try again."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-md space-y-6">
        <p className="text-center text-lg font-semibold text-navy-950">RentPilot</p>
        {loading && <p className="text-center text-sm text-slate-500">Loading invoice…</p>}
        {error && <Notice>{error}</Notice>}
        {invoice && <InvoiceView invoice={invoice} />}
        <p className="text-center text-xs text-slate-400">
          <Link href="/" className="hover:text-slate-600">
            About RentPilot
          </Link>
        </p>
      </div>
    </main>
  );
}

function InvoiceView({ invoice }: { invoice: PublicInvoice }) {
  return (
    <Card title={`${invoice.business_name} · ${invoice.reference}`}>
      <dl className="grid grid-cols-2 gap-4 text-sm">
        <Detail label="Amount" value={formatMoney(invoice.amount_minor, invoice.currency)} />
        <Detail label="Paid" value={formatMoney(invoice.paid_minor, invoice.currency)} />
        <Detail label="Balance" value={formatMoney(invoice.balance_minor, invoice.currency)} strong />
        <Detail label="Due" value={invoice.due_date} />
      </dl>
      <p className="mt-3 text-sm text-slate-500">Status: {STATUS_TEXT[invoice.status] ?? invoice.status}</p>
      <div className="mt-6 border-t border-slate-200 pt-6">
        <PaymentInstructions invoice={invoice} />
      </div>
    </Card>
  );
}

function Detail({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className={`mt-1 ${strong ? "text-lg font-semibold text-navy-950" : "text-slate-800"}`}>{value}</dd>
    </div>
  );
}

function PaymentInstructions({ invoice }: { invoice: PublicInvoice }) {
  if (invoice.balance_minor <= 0) {
    return <Notice tone="info">Thank you. This invoice is paid in full.</Notice>;
  }
  if (!invoice.paybill_number && !invoice.till_number) {
    return <Notice>Your landlord has not added M-Pesa details yet. Contact them directly.</Notice>;
  }

  const amount = formatMoney(invoice.balance_minor, invoice.currency);

  return (
    <div className="space-y-6 text-sm text-slate-700">
      {invoice.paybill_number && (
        <div className="space-y-2">
          <p className="font-semibold text-slate-900">Pay with M-Pesa Paybill (recommended)</p>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Open M-Pesa and choose Lipa na M-Pesa, then Paybill.</li>
            <li>
              Business number: <strong>{invoice.paybill_number}</strong>
            </li>
            <li>
              Account number: <strong>{invoice.account_code ?? "Ask your landlord"}</strong>
            </li>
            <li>
              Amount: <strong>{amount}</strong>
            </li>
          </ol>
          <p className="text-xs text-slate-500">
            Enter the account number exactly as shown so your payment is matched automatically.
          </p>
        </div>
      )}
      {invoice.till_number && (
        <div className="space-y-2">
          <p className="font-semibold text-slate-900">Pay with M-Pesa Buy Goods</p>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Open M-Pesa and choose Lipa na M-Pesa, then Buy Goods and Services.</li>
            <li>
              Till number: <strong>{invoice.till_number}</strong>
            </li>
            <li>
              Amount: <strong>{amount}</strong>
            </li>
          </ol>
          <p className="text-xs text-slate-500">
            After paying, send your M-Pesa confirmation message to your landlord so it can be recorded.
          </p>
        </div>
      )}
    </div>
  );
}
