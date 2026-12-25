"use client";

import { useState } from "react";
import { downloadFile } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { formatMoney } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { AGING_BUCKETS, BUCKET_LABELS, type AgingRow } from "@/lib/types";
import { Card, EmptyState, Notice, secondaryButtonClass } from "@/components/ui";

export default function ReportsPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const aging = useApi<AgingRow[]>(base ? `${base}/reports/aging` : null);
  const [error, setError] = useState<string | null>(null);

  if (!active) return null;

  async function exportCsv() {
    setError(null);
    try {
      await downloadFile(`${base}/reports/open-invoices.csv`, "open-invoices.csv");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Reports</h1>
        <button onClick={() => void exportCsv()} className={secondaryButtonClass}>
          Download open invoices (CSV)
        </button>
      </div>
      {error && <Notice>{error}</Notice>}
      {aging.error && <Notice>{aging.error}</Notice>}

      <Card title="Aging by currency">
        {aging.data?.length === 0 && <EmptyState>Nothing outstanding.</EmptyState>}
        {aging.data && aging.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Currency</th>
                  {AGING_BUCKETS.map((b) => (
                    <th key={b} className="pr-4 text-right">
                      {BUCKET_LABELS[b]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {aging.data.map((row) => (
                  <tr key={row.currency}>
                    <td className="py-2 pr-4 font-medium text-slate-900">{row.currency}</td>
                    {AGING_BUCKETS.map((b) => (
                      <td key={b} className="pr-4 text-right">
                        {formatMoney(row.buckets[b] ?? 0, row.currency)}
                      </td>
                    ))}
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
