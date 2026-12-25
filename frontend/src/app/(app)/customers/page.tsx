"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { useApi } from "@/lib/use-api";
import type { Customer } from "@/lib/types";
import { Card, EmptyState, Notice, buttonClass, inputClass } from "@/components/ui";

export default function CustomersPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const customers = useApi<Customer[]>(base ? `${base}/customers?limit=100` : null);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [country, setCountry] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!active) return null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api(`${base}/customers`, {
        method: "POST",
        body: JSON.stringify({
          name,
          email: email || null,
          country: country ? country.toUpperCase() : null,
        }),
      });
      setName("");
      setEmail("");
      setCountry("");
      await customers.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the customer");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-emerald-600">Portfolio</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Tenants</h1>
      </div>
      {error && <Notice>{error}</Notice>}
      {customers.error && <Notice>{customers.error}</Notice>}

      <Card title="Add a tenant">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-4">
          <input required placeholder="Name" className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
          <input type="email" placeholder="Email (optional)" className={inputClass} value={email} onChange={(e) => setEmail(e.target.value)} />
          <input maxLength={2} placeholder="Country code, e.g. KE" className={inputClass} value={country} onChange={(e) => setCountry(e.target.value)} />
          <button type="submit" disabled={busy} className={buttonClass}>
            Save tenant
          </button>
        </form>
      </Card>

      <Card
        title="Your tenants"
        action={
          <input
            type="search"
            aria-label="Search tenants"
            placeholder="Search tenants"
            className="w-40 rounded-xl border border-slate-200 px-3 py-2 text-xs shadow-sm focus:border-emerald-500 focus:outline-none sm:w-52"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        }
      >
        {customers.data?.length === 0 && <EmptyState>No tenants yet.</EmptyState>}
        {customers.data && customers.data.length > 0 && (
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-400">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="pr-4">Email</th>
                <th className="pr-4">Country</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {customers.data.filter((c) => c.name.toLowerCase().includes(search.toLowerCase()) || c.email?.toLowerCase().includes(search.toLowerCase())).map((c) => (
                <tr key={c.id}>
                  <td className="py-2 pr-4 font-medium text-slate-900">{c.name}</td>
                  <td className="pr-4">{c.email ?? "—"}</td>
                  <td className="pr-4">{c.country ?? "—"}</td>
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
