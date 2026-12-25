import Link from "next/link";
import type { ReactNode } from "react";

// Replace with an address you monitor. Used by the Privacy and Terms pages.
export const LEGAL_CONTACT_EMAIL = "hello@rentpilot.example";

export function LegalLayout({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  return (
    <main className="min-h-screen bg-white">
      <header className="mx-auto flex max-w-3xl items-center justify-between px-6 py-6">
        <Link href="/" className="font-semibold text-slate-950">
          RentPilot
        </Link>
        <Link href="/" className="text-sm text-emerald-700 hover:underline">
          Back to home
        </Link>
      </header>
      <article className="mx-auto max-w-3xl px-6 pb-20">
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">{title}</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated: {updated}</p>
        <div className="mt-10 space-y-8 text-[15px] leading-7 text-slate-700">{children}</div>
      </article>
    </main>
  );
}
