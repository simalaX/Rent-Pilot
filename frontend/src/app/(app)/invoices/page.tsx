"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { formatMoney, parseMinor } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import type { Customer, Invoice } from "@/lib/types";
import { Card, EmptyState, Notice, StatusBadge, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";

type Message = { tone: "error" | "info"; text: string } | null;

export default function InvoicesPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const invoices = useApi<Invoice[]>(base ? `${base}/invoices?limit=100` : null);
  const customers = useApi<Customer[]>(base ? `${base}/customers?limit=100` : null);

  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [search, setSearch] = useState("");

  const [customerId, setCustomerId] = useState("");
  const [reference, setReference] = useState("");
  const [currency, setCurrency] = useState(active?.default_currency ?? "KES");
  const [amount, setAmount] = useState("");
  const [dueDate, setDueDate] = useState("");

  const [payAmount, setPayAmount] = useState("");
  const [payReference, setPayReference] = useState("");

  if (!active) return null;

  const customerName = (id: string) => customers.data?.find((c) => c.id === id)?.name ?? "Unknown";
  const selected = invoices.data?.find((i) => i.id === selectedId) ?? null;

  async function run(action: () => Promise<void>, success: string) {
    setBusy(true);
    setMessage(null);
    try {
      await action();
      setMessage({ tone: "info", text: success });
      await invoices.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Something went wrong" });
    } finally {
      setBusy(false);
    }
  }

  function createInvoice(e: FormEvent) {
    e.preventDefault();
    const minor = parseMinor(amount, currency);
    if (minor === null) {
      setMessage({ tone: "error", text: `Enter a valid amount for ${currency}` });
      return;
    }
    void run(async () => {
      await api(`${base}/invoices`, {
        method: "POST",
        body: JSON.stringify({ customer_id: customerId, reference, currency, amount_minor: minor, due_date: dueDate }),
      });
      setReference("");
      setAmount("");
      setDueDate("");
    }, "Invoice created as a draft. Send it to start collections.");
  }

  function sendInvoice(id: string) {
    void run(async () => {
      await api(`${base}/invoices/${id}/send`, { method: "POST" });
    }, "Invoice sent");
  }

  function recordPayment(e: FormEvent) {
    e.preventDefault();
    if (!selected) return;
    const minor = parseMinor(payAmount, selected.currency);
    if (minor === null) {
      setMessage({ tone: "error", text: `Enter a valid amount for ${selected.currency}` });
      return;
    }
    void run(async () => {
      await api(`${base}/invoices/${selected.id}/payments/manual`, {
        method: "POST",
        body: JSON.stringify({ amount_minor: minor, currency: selected.currency, reference: payReference }),
      });
      setPayAmount("");
      setPayReference("");
    }, "Payment recorded");
  }

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-emerald-600">Collections</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Rent &amp; Payments</h1>
      </div>
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {invoices.error && <Notice>{invoices.error}</Notice>}

      <Card title="Create rent invoice">
        <form onSubmit={createInvoice} className="grid gap-3 md:grid-cols-6">
          <select required className={`${inputClass} md:col-span-2`} value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">Select tenant</option>
            {customers.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <input required placeholder="Reference" className={inputClass} value={reference} onChange={(e) => setReference(e.target.value)} />
          <input required maxLength={3} placeholder="Currency" className={inputClass} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} />
          <input required placeholder="Amount, e.g. 1500.00" className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
          <input required type="date" className={inputClass} value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
          <button type="submit" disabled={busy || !customerId} className={buttonClass}>
            Create draft
          </button>
        </form>
        {customers.data?.length === 0 && (
          <p className="mt-3 text-xs text-slate-500">Add a tenant first, on the Tenants page.</p>
        )}
      </Card>

      <Card
        title="Rent bills"
        action={
          <input
            type="search"
            aria-label="Search rent bills"
            placeholder="Search bills"
            className="w-36 rounded-xl border border-slate-200 px-3 py-2 text-xs shadow-sm focus:border-emerald-500 focus:outline-none sm:w-48"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        }
      >
        {invoices.data?.length === 0 && <EmptyState>No rent bills yet.</EmptyState>}
        {invoices.data && invoices.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Reference</th>
                  <th className="pr-4">Tenant</th>
                  <th className="pr-4">Due</th>
                  <th className="pr-4 text-right">Amount</th>
                  <th className="pr-4 text-right">Balance</th>
                  <th className="pr-4">Status</th>
                  <th />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.data
                  .filter((inv) => `${inv.reference} ${customerName(inv.customer_id)} ${inv.status}`.toLowerCase().includes(search.toLowerCase()))
                  .map((inv) => (
                  <tr key={inv.id} className={selectedId === inv.id ? "bg-emerald-50" : ""}>
                    <td className="py-2 pr-4 font-medium text-slate-900">{inv.reference}</td>
                    <td className="pr-4">{customerName(inv.customer_id)}</td>
                    <td className="pr-4">{inv.due_date}</td>
                    <td className="pr-4 text-right">{formatMoney(inv.amount_minor, inv.currency)}</td>
                    <td className="pr-4 text-right">{formatMoney(inv.balance_minor, inv.currency)}</td>
                    <td className="pr-4">
                      <StatusBadge status={inv.status} />
                    </td>
                    <td className="space-x-2 whitespace-nowrap py-2 text-right">
                      {inv.status === "draft" && (
                        <button disabled={busy} onClick={() => sendInvoice(inv.id)} className={secondaryButtonClass}>
                          Send
                        </button>
                      )}
                      {(inv.status === "sent" || inv.status === "partially_paid") && (
                        <button onClick={() => setSelectedId(inv.id)} className={secondaryButtonClass}>
                          Record payment
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {selected && (
        <Card
          title={`Record a payment on ${selected.reference}`}
          action={
            <button onClick={() => setSelectedId(null)} className="text-sm text-slate-500 hover:underline">
              Close
            </button>
          }
        >
          <form onSubmit={recordPayment} className="grid gap-3 md:grid-cols-4">
            <input required placeholder={`Amount in ${selected.currency}`} className={inputClass} value={payAmount} onChange={(e) => setPayAmount(e.target.value)} />
            <input required placeholder="Transaction reference, e.g. M-Pesa code" className={`${inputClass} md:col-span-2`} value={payReference} onChange={(e) => setPayReference(e.target.value)} />
            <button type="submit" disabled={busy} className={buttonClass}>
              Record payment
            </button>
          </form>
          <p className="mt-3 text-xs text-slate-500">
            Balance: {formatMoney(selected.balance_minor, selected.currency)}. Record only payments you have confirmed in your bank or M-Pesa account.
          </p>
        </Card>
      )}
    </div>
  );
}
