"use client";

import Link from "next/link";
import { useBusiness } from "@/lib/business-context";
import { formatMoney } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { AGING_BUCKETS, BUCKET_LABELS, type AgingRow, type CurrencySummary, type QueueItem } from "@/lib/types";
import { Card, EmptyState, Notice, PriorityBadge, Stat } from "@/components/ui";
import { AlertCircle, ArrowRight, CircleDollarSign, WalletCards } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const BUCKET_COLORS = ["bg-emerald-400", "bg-amber-300", "bg-orange-400", "bg-red-400", "bg-red-700"];

export default function OverviewPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const summary = useApi<CurrencySummary[]>(base ? `${base}/invoices/summary` : null);
  const aging = useApi<AgingRow[]>(base ? `${base}/reports/aging` : null);
  const queue = useApi<QueueItem[]>(base ? `${base}/collections/queue?limit=5` : null);

  if (!active) return null;
  const error = summary.error ?? aging.error ?? queue.error;

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-emerald-600">December overview</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Good morning</h1>
      </div>
      {error && <Notice>{error}</Notice>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {summary.data?.length === 0 && (
          <Card>
            <EmptyState>No sent rent bills yet. Create a bill and send it to see balances here.</EmptyState>
          </Card>
        )}
        {summary.data?.map((row) => (
          <div key={row.currency} className="contents">
            <Card title="Outstanding rent">
              <div className="flex items-start justify-between">
                <Stat
                  label={`${row.currency} balance`}
                  value={formatMoney(row.outstanding_minor, row.currency)}
                  hint={`${row.open_invoices} open rent bill(s)`}
                />
                <span className="rounded-xl bg-navy-50 p-2.5 text-navy-900">
                  <WalletCards size={18} />
                </span>
              </div>
            </Card>
            <Card title="Overdue rent">
              <div className="flex items-start justify-between">
                <Stat label={row.currency} value={formatMoney(row.overdue_minor, row.currency)} hint="Requires attention" />
                <span className="rounded-xl bg-red-50 p-2.5 text-red-600">
                  <AlertCircle size={18} />
                </span>
              </div>
            </Card>
            <Card title="Open rent bills">
              <div className="flex items-start justify-between">
                <Stat label="Active" value={String(row.open_invoices)} hint="Across all properties" />
                <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
                  <ReceiptIcon />
                </span>
              </div>
            </Card>
            <Card title="Collection health">
              <div className="flex items-start justify-between">
                <Stat
                  label="Overdue share"
                  value={row.outstanding_minor > 0 ? `${Math.round((row.overdue_minor / row.outstanding_minor) * 100)}%` : "0%"}
                  hint="Of outstanding rent"
                />
                <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
                  <CircleDollarSign size={18} />
                </span>
              </div>
            </Card>
          </div>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(280px,0.8fr)]">
        <Card title="Rent aging">
          {aging.data?.length === 0 && <EmptyState>Nothing outstanding.</EmptyState>}
          {aging.data?.map((row) => {
            const chartData = AGING_BUCKETS.map((bucket) => ({
              name: BUCKET_LABELS[bucket],
              amount: row.buckets[bucket] ?? 0,
            }));
            return (
              <div key={row.currency}>
                <div className="mb-4 flex items-center justify-between">
                  <span className="text-xs font-medium uppercase tracking-wide text-slate-400">{row.currency}</span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">Outstanding rent</span>
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                      <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: "#64748B", fontSize: 11 }} />
                      <YAxis axisLine={false} tickLine={false} tick={{ fill: "#94A3B8", fontSize: 11 }} />
                      <Tooltip
                        cursor={{ fill: "#F8FAFC" }}
                        formatter={(value) => [formatMoney(Number(value), row.currency), "Balance"]}
                      />
                      <Bar dataKey="amount" fill="#10B981" radius={[8, 8, 0, 0]} maxBarSize={48} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            );
          })}
        </Card>

        <Card
          title="Needs attention"
          action={
            <Link href="/collections" className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:text-emerald-800">
              View all <ArrowRight size={14} />
            </Link>
          }
        >
          {queue.data?.length === 0 && <EmptyState>No open rent bills need attention.</EmptyState>}
          <ul className="divide-y divide-slate-100">
            {queue.data?.map((item) => (
              <li key={item.invoice_id} className="py-3.5 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-navy-950">{item.customer_name}</div>
                    <div className="mt-1 text-xs text-slate-500">{item.reference}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm font-semibold text-navy-950">{formatMoney(item.balance_minor, item.currency)}</div>
                    <div className="mt-1">
                      <PriorityBadge priority={item.priority} />
                    </div>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {summary.data?.map((row) => (
        <Card key={`aging-${row.currency}`} title="Aging summary" action={<span className="text-xs font-medium text-slate-400">{row.currency}</span>}>
          {aging.data?.length === 0 && <EmptyState>Nothing outstanding.</EmptyState>}
          <div className="space-y-5">
            {aging.data?.map((agingRow) =>
              agingRow.currency === row.currency ? (
                <div key={agingRow.currency}>
                  {AGING_BUCKETS.map((bucket) => {
                    const value = agingRow.buckets[bucket] ?? 0;
                    const total = AGING_BUCKETS.reduce((sum, b) => sum + (agingRow.buckets[b] ?? 0), 0);
                    return (
                      <div key={bucket} className="mb-3">
                        <div className="mb-1.5 flex justify-between text-xs">
                          <span className="font-medium text-slate-600">{BUCKET_LABELS[bucket]}</span>
                          <span className="text-slate-500">{formatMoney(value, row.currency)}</span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full bg-emerald-500"
                            style={{ width: `${total ? (value / total) * 100 : 0}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : null,
            )}
          </div>
        </Card>
      ))}
    </div>
  );
}

function ReceiptIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 2v20l2-2 2 2 2-2 2 2 2-2 2 2 2-2 2 2V2l-2 2-2-2-2 2-2-2-2 2-2-2Z" />
      <path d="M8 8h8M8 12h8M8 16h5" />
    </svg>
  );
}
