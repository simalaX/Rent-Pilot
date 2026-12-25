"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { AppShell } from "@/components/AppShell";
import { BusinessProvider } from "@/lib/business-context";
import { api } from "@/lib/api";

export default function AppLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;
    const handleUnauthorized = () => router.replace("/login");
    window.addEventListener("rentpilot:unauthorized", handleUnauthorized);
    api("/auth/me")
      .then(() => {
        if (active) setReady(true);
      })
      .catch(() => router.replace("/login"));
    return () => {
      active = false;
      window.removeEventListener("rentpilot:unauthorized", handleUnauthorized);
    };
  }, [router]);

  if (!ready) return <div className="p-8 text-sm text-slate-500">Loading…</div>;

  return (
    <BusinessProvider>
      <AppShell>{children}</AppShell>
    </BusinessProvider>
  );
}
