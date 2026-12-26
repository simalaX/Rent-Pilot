"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { formatMoney, parseMinor } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import type { Customer } from "@/lib/types";
import { Card, EmptyState, Notice, buttonClass, inputClass } from "@/components/ui";

type Message = { tone: "error" | "info"; text: string } | null;

export default function CustomersPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const customers = useApi<Customer[]>(base ? `${base}/customers?limit=100` : null);

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [unit, setUnit] = useState("");
  const [email, setEmail] = useState("");
  const [deposit, setDeposit] = useState("");
  const [rent, setRent] = useState("");
  const [dueDay, setDueDay] = useState("");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);

  if (!active) return null;

  const currency = active.default_currency;

  function clearForm() {
    setName("");
    setPhone("");
    setUnit("");
    setEmail("");
    setDeposit("");
    setRent("");
    setDueDay("");
  }

  // Builds the request body, or returns null after explaining what is wrong with the form.
  function buildPayload(): Record<string, unknown> | null {
    const payload: Record<string, unknown> = {
      name: name.trim(),
      phone: phone.trim(),
      unit_label: unit.trim(),
      email: email.trim() || null,
    };
    if (deposit.trim()) {
      const minor = parseMinor(deposit, currency);
      if (minor === null) {
        setMessage({ tone: "error", text: `Enter a valid deposit in ${currency}` });
        return null;
      }
      payload.deposit_minor = minor;
    }
    if (rent.trim() || dueDay.trim()) {
      const minor = parseMinor(rent, currency);
      const day = Number(dueDay);
      if (minor === null || !Number.isInteger(day) || day < 1 || day > 31) {
        setMessage({ tone: "error", text: "Monthly rent needs an amount and a due day from 1 to 31" });
        return null;
      }
      payload.monthly_rent_minor = minor;
      payload.rent_currency = currency;
      payload.rent_due_day = day;
    }
    return payload;
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setMessage(null);
    const payload = buildPayload();
    if (!payload) return;
    setBusy(true);
    try {
      await api(`${base}/customers`, { method: "POST", body: JSON.stringify(payload) });
      clearForm();
      setMessage({ tone: "info", text: "Tenant saved" });
      await customers.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not save the tenant" });
    } finally {
      setBusy(false);
    }
  }

  async function removeTenant(tenant: Customer) {
    if (!window.confirm(`Remove ${tenant.name}? Their records stay on file, but they will no longer appear as an active tenant.`)) {
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      await api(`${base}/customers/${tenant.id}`, { method: "DELETE" });
      setMessage({ tone: "info", text: `${tenant.name} has been removed` });
      await customers.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not remove the tenant" });
    } finally {
      setBusy(false);
    }
  }

  const term = search.trim().toLowerCase();
  const visible = (customers.data ?? []).filter(
    (c) =>
      !term ||
      [c.name, c.phone, c.unit_label, c.account_code, c.email].some((value) => value?.toLowerCase().includes(term)),
  );

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-emerald-600">Portfolio</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Tenants</h1>
      </div>
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {customers.error && <Notice>{customers.error}</Notice>}

      <Card title="Add a tenant">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-4">
          <input required placeholder="Full name" className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
          <input
            required
            inputMode="tel"
            placeholder="Mobile, e.g. 0712 345 678"
            className={inputClass}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
          <input required placeholder="House number, e.g. A12" className={inputClass} value={unit} onChange={(e) => setUnit(e.target.value)} />
          <input type="email" placeholder="Email (optional)" className={inputClass} value={email} onChange={(e) => setEmail(e.target.value)} />
          <input
            inputMode="decimal"
            placeholder={`Deposit in ${currency} (optional)`}
            className={inputClass}
            value={deposit}
            onChange={(e) => setDeposit(e.target.value)}
          />
          <input
            inputMode="decimal"
            placeholder={`Monthly rent in ${currency} (optional)`}
            className={inputClass}
            value={rent}
            onChange={(e) => setRent(e.target.value)}
          />
          <input
            inputMode="numeric"
            placeholder="Rent due day, 1–31"
            className={inputClass}
            value={dueDay}
            onChange={(e) => setDueDay(e.target.value)}
          />
          <button type="submit" disabled={busy} className={buttonClass}>
            Save tenant
          </button>
        </form>
        <p className="mt-3 text-xs text-slate-500">
          Rent is billed each month only when the amount and due day are both set. Each tenant gets an account code
          they enter as the M-Pesa account number.
        </p>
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
        {customers.data && customers.data.length > 0 && visible.length === 0 && (
          <EmptyState>No tenants match that search.</EmptyState>
        )}
        {visible.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="pr-4">Mobile</th>
                  <th className="pr-4">House no.</th>
                  <th className="pr-4">Account code</th>
                  <th className="pr-4 text-right">Deposit</th>
                  <th className="pr-4">Rent</th>
                  <th />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visible.map((c) => (
                  <tr key={c.id}>
                    <td className="py-2 pr-4 font-medium text-slate-900">{c.name}</td>
                    <td className="pr-4">{c.phone ?? "—"}</td>
                    <td className="pr-4">{c.unit_label ?? "—"}</td>
                    <td className="pr-4 font-mono text-xs">{c.account_code ?? "—"}</td>
                    <td className="pr-4 text-right">
                      {c.deposit_minor === null ? "—" : formatMoney(c.deposit_minor, currency)}
                    </td>
                    <td className="pr-4">
                      {c.monthly_rent_minor === null || !c.rent_currency
                        ? "—"
                        : `${formatMoney(c.monthly_rent_minor, c.rent_currency)} · due day ${c.rent_due_day ?? "?"}`}
                    </td>
                    <td className="py-2 text-right">
                      <button
                        disabled={busy}
                        onClick={() => void removeTenant(c)}
                        className="text-sm font-medium text-red-700 hover:underline disabled:opacity-50"
                      >
                        Remove
                      </button>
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
