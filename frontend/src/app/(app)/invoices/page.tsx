"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { formatMoney, parseMinor } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import type { BillingRunResult, ChargeType, Customer, Invoice, ShareLink } from "@/lib/types";
import { Card, EmptyState, Notice, StatusBadge, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";

type Message = { tone: "error" | "info"; text: string } | null;

// Invoices that can still be shared with a tenant.
const SHAREABLE = ["draft", "sent", "partially_paid"];
// Invoices that accept a manually recorded payment.
const PAYABLE = ["sent", "partially_paid"];

const CHARGE_LABELS: Record<ChargeType, string> = {
  rent: "Rent",
  deposit: "Deposit",
  general: "General",
};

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
  const [invoiceCurrency, setInvoiceCurrency] = useState(active?.default_currency ?? "KES");
  const [amount, setAmount] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [chargeType, setChargeType] = useState<"general" | "deposit">("general");

  const [billingPeriod, setBillingPeriod] = useState("");

  const [payAmount, setPayAmount] = useState("");
  const [payReference, setPayReference] = useState("");

  if (!active) return null;

  const businessName = active.name;
  const currency = active.default_currency;
  const selected = invoices.data?.find((i) => i.id === selectedId) ?? null;

  function tenantName(id: string): string {
    return customers.data?.find((c) => c.id === id)?.name ?? "Unknown";
  }

  function tenantLabel(id: string): string {
    const tenant = customers.data?.find((c) => c.id === id);
    if (!tenant) return "Unknown";
    return tenant.unit_label ? `${tenant.name} · ${tenant.unit_label}` : tenant.name;
  }

  // Runs an action, shows its result, and refreshes the list.
  async function run(action: () => Promise<string | void>) {
    setBusy(true);
    setMessage(null);
    try {
      const text = await action();
      if (text) setMessage({ tone: "info", text });
      await invoices.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Something went wrong" });
    } finally {
      setBusy(false);
    }
  }

  function createInvoice(e: FormEvent) {
    e.preventDefault();
    const minor = parseMinor(amount, invoiceCurrency);
    if (minor === null) {
      setMessage({ tone: "error", text: `Enter a valid amount for ${invoiceCurrency}` });
      return;
    }
    void run(async () => {
      await api(`${base}/invoices`, {
        method: "POST",
        body: JSON.stringify({
          customer_id: customerId,
          reference,
          currency: invoiceCurrency,
          amount_minor: minor,
          due_date: dueDate,
          charge_type: chargeType,
        }),
      });
      setReference("");
      setAmount("");
      setDueDate("");
      return "Bill created as a draft. Share it with the tenant to start collecting.";
    });
  }

  function runBilling(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      const result = await api<BillingRunResult>(`${base}/billing-runs`, {
        method: "POST",
        body: JSON.stringify({ billing_period: billingPeriod }),
      });
      return (
        `${result.created} rent bill(s) created for ${result.billing_period}. ` +
        `${result.skipped_existing} were already billed. ` +
        `${result.skipped_without_rent_account} tenant(s) have no rent amount set.`
      );
    });
  }

  // Opens WhatsApp with the payment link. The window is opened first, while the click still counts
  // as a user action, so browsers do not block it; then it is pointed at WhatsApp.
  async function shareOnWhatsApp(invoice: Invoice) {
    const popup = window.open("about:blank", "_blank");
    setBusy(true);
    setMessage(null);
    try {
      const link = await api<ShareLink>(`${base}/invoices/${invoice.id}/share`, { method: "POST" });
      if (link.customer_phone) {
        const text = [
          `Hello ${link.customer_name}, this is ${businessName}.`,
          `Balance due on ${link.reference}: ${formatMoney(link.balance_minor, link.currency)}, due ${invoice.due_date}.`,
          `See the details and how to pay here: ${link.share_url}`,
        ].join("\n");
        const url = `https://wa.me/${link.customer_phone.replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
        if (popup) {
          popup.location.href = url;
        } else {
          window.open(url, "_blank");
        }
        setMessage({ tone: "info", text: "WhatsApp is open with the payment link. Tap send to deliver it." });
      } else {
        popup?.close();
        await navigator.clipboard.writeText(link.share_url);
        setMessage({
          tone: "info",
          text: `${link.customer_name} has no mobile number on file, so the link was copied instead.`,
        });
      }
      await invoices.reload();
    } catch (err) {
      popup?.close();
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not create the payment link" });
    } finally {
      setBusy(false);
    }
  }

  function copyLink(invoice: Invoice) {
    void run(async () => {
      const link = await api<ShareLink>(`${base}/invoices/${invoice.id}/share`, { method: "POST" });
      await navigator.clipboard.writeText(link.share_url);
      return "Payment link copied. Paste it into any message.";
    });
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
      return "Payment recorded";
    });
  }

  const term = search.trim().toLowerCase();
  const visible = (invoices.data ?? []).filter(
    (inv) => !term || `${inv.reference} ${tenantName(inv.customer_id)} ${inv.status}`.toLowerCase().includes(term),
  );

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-emerald-600">Collections</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Rent &amp; Payments</h1>
      </div>
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {invoices.error && <Notice>{invoices.error}</Notice>}

      <Card title="Monthly rent">
        <form onSubmit={runBilling} className="flex flex-wrap items-end gap-3">
          <label className="text-sm text-slate-600">
            Month
            <input
              type="month"
              required
              className={`${inputClass} mt-1 w-48`}
              value={billingPeriod}
              onChange={(e) => setBillingPeriod(e.target.value)}
            />
          </label>
          <button type="submit" disabled={busy || !billingPeriod} className={buttonClass}>
            Create rent bills
          </button>
        </form>
        <p className="mt-3 text-xs text-slate-500">
          Creates one rent bill for each tenant with a rent amount set. Running it again for the same month adds nothing.
        </p>
      </Card>

      <Card title="Create a bill">
        <form onSubmit={createInvoice} className="grid gap-3 md:grid-cols-4">
          <select
            required
            className={`${inputClass} md:col-span-2`}
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
          >
            <option value="">Select tenant</option>
            {customers.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.unit_label ? `${c.name} · ${c.unit_label}` : c.name}
              </option>
            ))}
          </select>
          <input required placeholder="Reference" className={inputClass} value={reference} onChange={(e) => setReference(e.target.value)} />
          <input
            required
            maxLength={3}
            placeholder="Currency"
            className={inputClass}
            value={invoiceCurrency}
            onChange={(e) => setInvoiceCurrency(e.target.value.toUpperCase())}
          />
          <input required placeholder="Amount, e.g. 1500.00" className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
          <input required type="date" className={inputClass} value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
          <select
            className={inputClass}
            value={chargeType}
            onChange={(e) => setChargeType(e.target.value as "general" | "deposit")}
          >
            <option value="general">General</option>
            <option value="deposit">Deposit</option>
          </select>
          <button type="submit" disabled={busy || !customerId} className={buttonClass}>
            Create draft
          </button>
        </form>
        {customers.data?.length === 0 && (
          <p className="mt-3 text-xs text-slate-500">Add a tenant first, on the Tenants page.</p>
        )}
      </Card>

      <Card
        title="Bills"
        action={
          <input
            type="search"
            aria-label="Search bills"
            placeholder="Search bills"
            className="w-36 rounded-xl border border-slate-200 px-3 py-2 text-xs shadow-sm focus:border-emerald-500 focus:outline-none sm:w-48"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        }
      >
        {invoices.data?.length === 0 && <EmptyState>No bills yet.</EmptyState>}
        {visible.length > 0 && (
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
                {visible.map((inv) => (
                  <tr key={inv.id} className={selectedId === inv.id ? "bg-emerald-50" : ""}>
                    <td className="py-2 pr-4">
                      <div className="font-medium text-slate-900">{inv.reference}</div>
                      <div className="text-xs text-slate-500">{CHARGE_LABELS[inv.charge_type]}</div>
                    </td>
                    <td className="pr-4">{tenantLabel(inv.customer_id)}</td>
                    <td className="pr-4">{inv.due_date}</td>
                    <td className="pr-4 text-right">{formatMoney(inv.amount_minor, inv.currency)}</td>
                    <td className="pr-4 text-right">{formatMoney(inv.balance_minor, inv.currency)}</td>
                    <td className="pr-4">
                      <StatusBadge status={inv.status} />
                    </td>
                    <td className="space-x-2 whitespace-nowrap py-2 text-right">
                      {SHAREABLE.includes(inv.status) && (
                        <>
                          <button disabled={busy} onClick={() => void shareOnWhatsApp(inv)} className={secondaryButtonClass}>
                            WhatsApp
                          </button>
                          <button disabled={busy} onClick={() => copyLink(inv)} className={secondaryButtonClass}>
                            Copy link
                          </button>
                        </>
                      )}
                      {PAYABLE.includes(inv.status) && (
                        <button disabled={busy} onClick={() => setSelectedId(inv.id)} className={secondaryButtonClass}>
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
            <input
              required
              placeholder="Transaction reference, e.g. M-Pesa code"
              className={`${inputClass} md:col-span-2`}
              value={payReference}
              onChange={(e) => setPayReference(e.target.value)}
            />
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
