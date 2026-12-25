"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { formatMoney, parseMinor } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import {
  type PromiseAnalytics,
  type PromiseRecord,
  type QueueItem,
  type Priority,
} from "@/lib/types";
import { Card, EmptyState, Notice, PriorityBadge, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";

type Message = { tone: "error" | "info"; text: string } | null;

const PRIORITY_CHOICES: Array<{ value: string; label: string }> = [
  { value: "", label: "Clear override (rules decide)" },
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export default function CollectionsPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const queue = useApi<QueueItem[]>(base ? `${base}/collections/queue?limit=100` : null);
  const promises = useApi<PromiseRecord[]>(base ? `${base}/promises?limit=100` : null);
  const analytics = useApi<PromiseAnalytics[]>(base ? `${base}/analytics/promises` : null);

  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);

  const [promiseInvoice, setPromiseInvoice] = useState("");
  const [promiseAmount, setPromiseAmount] = useState("");
  const [promiseDate, setPromiseDate] = useState("");
  const [promiseNotes, setPromiseNotes] = useState("");

  const [overrideInvoice, setOverrideInvoice] = useState("");
  const [overridePriority, setOverridePriority] = useState("");
  const [overrideReason, setOverrideReason] = useState("");

  if (!active) return null;

  const items = queue.data ?? [];
  const promiseItem = items.find((i) => i.invoice_id === promiseInvoice);

  // Run a mutation, show the outcome, and refresh every collections view.
  async function run(action: () => Promise<string | void>, fallback: string) {
    setBusy(true);
    setMessage(null);
    try {
      const text = (await action()) ?? fallback;
      setMessage({ tone: "info", text });
      await Promise.all([queue.reload(), promises.reload(), analytics.reload()]);
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Something went wrong" });
    } finally {
      setBusy(false);
    }
  }

  function sweep() {
    void run(async () => {
      const counts = await api<Record<string, number>>(`${base}/promises/sweep`, { method: "POST" });
      return `Sweep complete: ${counts.fulfilled} fulfilled, ${counts.partially_fulfilled} partly fulfilled, ${counts.missed} missed`;
    }, "Sweep complete");
  }

  function createPromise(e: FormEvent) {
    e.preventDefault();
    if (!promiseItem) return;
    const minor = parseMinor(promiseAmount, promiseItem.currency);
    if (minor === null) {
      setMessage({ tone: "error", text: `Enter a valid amount for ${promiseItem.currency}` });
      return;
    }
    void run(async () => {
      await api(`${base}/invoices/${promiseItem.invoice_id}/promises`, {
        method: "POST",
        body: JSON.stringify({ promised_minor: minor, promised_date: promiseDate, notes: promiseNotes || null }),
      });
      setPromiseAmount("");
      setPromiseDate("");
      setPromiseNotes("");
      return "Promise recorded. It counts only once the money arrives.";
    }, "Promise recorded");
  }

  function applyOverride(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      await api(`${base}/invoices/${overrideInvoice}/priority`, {
        method: "POST",
        body: JSON.stringify({
          priority: overridePriority === "" ? null : (overridePriority as Priority),
          reason: overrideReason || null,
        }),
      });
      setOverrideReason("");
      return "Priority updated";
    }, "Priority updated");
  }

  function cancelPromise(id: string) {
    void run(() => api(`${base}/promises/${id}/cancel`, { method: "POST" }).then(() => "Promise cancelled"), "Promise cancelled");
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Overdue Rent</h1>
        <button onClick={sweep} disabled={busy} className={secondaryButtonClass}>
          Resolve overdue promises
        </button>
      </div>
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {(queue.error || promises.error || analytics.error) && (
        <Notice>{queue.error ?? promises.error ?? analytics.error}</Notice>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {analytics.data?.map((row) => (
          <Card key={row.currency} title={`Promises · ${row.currency}`}>
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <dt className="text-slate-500">Made</dt>
              <dd className="text-right font-medium">{row.promises_made}</dd>
              <dt className="text-slate-500">Fulfilled</dt>
              <dd className="text-right font-medium">{row.fulfilled}</dd>
              <dt className="text-slate-500">Missed</dt>
              <dd className="text-right font-medium">{row.missed}</dd>
              <dt className="text-slate-500">Fulfilment rate</dt>
              <dd className="text-right font-medium">
                {row.fulfilment_rate === null ? "—" : `${Math.round(row.fulfilment_rate * 100)}%`}
              </dd>
              <dt className="text-slate-500">Collected</dt>
              <dd className="text-right font-medium">{formatMoney(row.amount_collected_minor, row.currency)}</dd>
            </dl>
          </Card>
        ))}
      </div>

      <Card title="Collection queue">
        {items.length === 0 && <EmptyState>No open invoices need attention.</EmptyState>}
        <ul className="divide-y divide-slate-100">
          {items.map((item) => (
            <li key={item.invoice_id} className="grid gap-2 py-3 md:grid-cols-[1fr_auto]">
              <div>
                <div className="text-sm font-medium text-slate-900">
                  {item.reference} · {item.customer_name}
                </div>
                <div className="mt-1 text-xs text-slate-500">{item.reasons.join(" · ") || "Not yet due"}</div>
              </div>
              <div className="flex items-center gap-3 text-sm">
                <span className="font-medium">{formatMoney(item.balance_minor, item.currency)}</span>
                <PriorityBadge priority={item.priority} />
              </div>
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Record a promise to pay">
          <form onSubmit={createPromise} className="grid gap-3 md:grid-cols-2">
            <select required className={`${inputClass} md:col-span-2`} value={promiseInvoice} onChange={(e) => setPromiseInvoice(e.target.value)}>
              <option value="">Select an open invoice</option>
              {items.map((item) => (
                <option key={item.invoice_id} value={item.invoice_id}>
                  {item.reference} · {item.customer_name} · {formatMoney(item.balance_minor, item.currency)}
                </option>
              ))}
            </select>
            <input required placeholder={promiseItem ? `Amount in ${promiseItem.currency}` : "Amount"} className={inputClass} value={promiseAmount} onChange={(e) => setPromiseAmount(e.target.value)} />
            <input required type="date" className={inputClass} value={promiseDate} onChange={(e) => setPromiseDate(e.target.value)} />
            <input placeholder="Notes (optional)" className={`${inputClass} md:col-span-2`} value={promiseNotes} onChange={(e) => setPromiseNotes(e.target.value)} />
            <button type="submit" disabled={busy || !promiseInvoice} className={`${buttonClass} md:col-span-2`}>
              Record promise
            </button>
          </form>
        </Card>

        <Card title="Set a priority override">
          <form onSubmit={applyOverride} className="grid gap-3 md:grid-cols-2">
            <select required className={`${inputClass} md:col-span-2`} value={overrideInvoice} onChange={(e) => setOverrideInvoice(e.target.value)}>
              <option value="">Select an open invoice</option>
              {items.map((item) => (
                <option key={item.invoice_id} value={item.invoice_id}>
                  {item.reference} · {item.customer_name}
                </option>
              ))}
            </select>
            <select className={inputClass} value={overridePriority} onChange={(e) => setOverridePriority(e.target.value)}>
              {PRIORITY_CHOICES.map((choice) => (
                <option key={choice.label} value={choice.value}>
                  {choice.label}
                </option>
              ))}
            </select>
            <input placeholder="Reason (required to set a level)" className={inputClass} value={overrideReason} onChange={(e) => setOverrideReason(e.target.value)} />
            <button type="submit" disabled={busy || !overrideInvoice} className={`${buttonClass} md:col-span-2`}>
              Apply
            </button>
          </form>
        </Card>
      </div>

      <Card title="Promises">
        {promises.data?.length === 0 && <EmptyState>No promises recorded yet.</EmptyState>}
        {promises.data && promises.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Promised date</th>
                  <th className="pr-4 text-right">Amount</th>
                  <th className="pr-4">Status</th>
                  <th className="pr-4">Notes</th>
                  <th />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {promises.data.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2 pr-4">{p.promised_date}</td>
                    <td className="pr-4 text-right">
                      {p.currency ? formatMoney(p.promised_minor, p.currency) : `${p.promised_minor} (minor units)`}
                    </td>
                    <td className="pr-4 capitalize">{p.status.replace("_", " ")}</td>
                    <td className="pr-4 text-slate-500">{p.notes ?? "—"}</td>
                    <td className="text-right">
                      {p.status === "pending" && (
                        <button disabled={busy} onClick={() => cancelPromise(p.id)} className={secondaryButtonClass}>
                          Cancel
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
    </div>
  );
}
