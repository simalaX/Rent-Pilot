"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { Card, Notice, buttonClass, inputClass } from "@/components/ui";
import {
  BarChart3,
  Building2,
  CircleDollarSign,
  LayoutDashboard,
  LogOut,
  Settings,
  Users,
  WalletCards,
} from "lucide-react";

const NAV = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard, ownerOnly: false },
  { href: "/invoices", label: "Rent & Payments", icon: WalletCards, ownerOnly: false },
  { href: "/customers", label: "Tenants", icon: Users, ownerOnly: false },
  { href: "/collections", label: "Overdue Rent", icon: CircleDollarSign, ownerOnly: false },
  { href: "/reports", label: "Reports", icon: BarChart3, ownerOnly: false },
  { href: "/settings", label: "Settings", icon: Settings, ownerOnly: true },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { active } = useBusiness();
  const items = NAV.filter((item) => !item.ownerOnly || active?.role === "owner");

  async function signOut() {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[248px] flex-col border-r border-navy-800/60 bg-navy-950 px-4 py-5 text-slate-100 lg:flex">
        <div className="mb-8 flex items-center gap-3 px-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-sm font-bold text-navy-950">
            <Building2 size={18} strokeWidth={2.4} />
          </span>
          <div>
            <div className="text-[17px] font-semibold tracking-tight">RentPilot</div>
            <div className="text-[11px] text-slate-400">Property workspace</div>
          </div>
        </div>
        <nav className="space-y-1">
          {items.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-emerald-500 text-navy-950 shadow-sm"
                    : "text-slate-300 hover:bg-navy-900 hover:text-white"
                }`}
              >
                <Icon size={18} strokeWidth={isActive ? 2.4 : 2} />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <button
          onClick={() => void signOut()}
          className="mt-auto flex items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium text-slate-400 transition hover:bg-navy-900 hover:text-white"
        >
          <LogOut size={18} />
          Sign out
        </button>
      </aside>
      <div className="min-w-0 flex-1 lg:ml-[248px]">
        <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 lg:hidden">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500 text-navy-950">
              <Building2 size={16} />
            </span>
            <span className="font-semibold text-navy-950">RentPilot</span>
          </div>
          <div className="ml-auto">
            <BusinessSwitcher />
          </div>
        </header>
        <main className="mx-auto max-w-[1440px] px-4 py-6 pb-24 sm:px-6 lg:px-8 lg:pb-8">
          <Content>{children}</Content>
        </main>
      </div>
      <nav className="fixed inset-x-3 bottom-3 z-50 flex items-center justify-around rounded-2xl border border-slate-200 bg-white/95 px-1 py-2 shadow-xl backdrop-blur lg:hidden">
        {items.slice(0, 5).map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex min-w-[54px] flex-col items-center gap-1 rounded-xl px-2 py-1.5 text-[10px] ${
                isActive ? "bg-emerald-50 text-emerald-700" : "text-slate-500"
              }`}
            >
              <Icon size={17} />
              <span className="truncate">
                {item.label === "Rent & Payments" ? "Payments" : item.label === "Overdue Rent" ? "Overdue" : item.label}
              </span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}

function BusinessSwitcher() {
  const { businesses, active, setActiveId } = useBusiness();
  if (businesses.length === 0) return null;
  return (
    <select
      aria-label="Active business"
      className="rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
      value={active?.id ?? ""}
      onChange={(e) => setActiveId(e.target.value)}
    >
      {businesses.map((b) => (
        <option key={b.id} value={b.id}>
          {b.name}
        </option>
      ))}
    </select>
  );
}

function Content({ children }: { children: ReactNode }) {
  const { businesses, loading, error, reload } = useBusiness();
  if (loading && businesses.length === 0) {
    return <p className="text-sm text-slate-500">Loading your businesses…</p>;
  }
  if (error) {
    return (
      <Notice>
        {error}{" "}
        <button className="underline" onClick={() => void reload()}>
          Retry
        </button>
      </Notice>
    );
  }
  if (businesses.length === 0) {
    return <Onboarding onCreated={() => void reload()} />;
  }
  return <>{children}</>;
}

function Onboarding({ onCreated }: { onCreated: () => void }) {
  const [name, setName] = useState("");
  const [currency, setCurrency] = useState("KES");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/businesses", { method: "POST", body: JSON.stringify({ name, default_currency: currency }) });
      onCreated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the business");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-lg">
      <Card title="Create your property portfolio">
        <p className="mb-4 text-sm text-slate-600">
          Set up the portfolio you manage. You can add more properties later.
        </p>
        {error && <div className="mb-4"><Notice>{error}</Notice></div>}
        <form onSubmit={submit} className="space-y-3">
          <input required placeholder="Portfolio name" className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
          <input
            required
            maxLength={3}
            placeholder="Default currency (e.g. KES)"
            className={inputClass}
            value={currency}
            onChange={(e) => setCurrency(e.target.value.toUpperCase())}
          />
          <button type="submit" disabled={busy} className={buttonClass}>
            Create business
          </button>
        </form>
      </Card>
    </div>
  );
}
