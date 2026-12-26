"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, Notice, buttonClass } from "@/components/ui";

export default function InvitePage() {
  const [token, setToken] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [joined, setJoined] = useState(false);

  useEffect(() => {
    setToken(new URLSearchParams(window.location.search).get("token"));
    setReady(true);
  }, []);

  async function accept() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await api("/invites/accept", { method: "POST", body: JSON.stringify({ token }) });
      setJoined(true);
      // The invite is used up, so remove the token from the address bar.
      window.history.replaceState(null, "", window.location.pathname);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not accept the invite");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-12">
      <div className="mx-auto max-w-md space-y-6">
        <p className="text-center text-lg font-semibold text-navy-950">RentPilot</p>
        <Card title="Join a team">
          {!ready && <p className="text-sm text-slate-500">Loading…</p>}
          {ready && !token && (
            <Notice>This invite link is incomplete. Ask the business owner to send it again.</Notice>
          )}
          {ready && token && !joined && (
            <div className="space-y-4">
              <p className="text-sm text-slate-600">
                You have been invited to help manage a property business on RentPilot. Sign in with the email address
                this invite was sent to, then accept.
              </p>
              {error && <Notice>{error}</Notice>}
              <button type="button" disabled={busy} onClick={() => void accept()} className={`${buttonClass} w-full`}>
                Accept invitation
              </button>
              <p className="text-center text-xs text-slate-500">
                Not signed in?{" "}
                <Link href="/login" className="font-semibold text-emerald-700 hover:underline">
                  Sign in
                </Link>{" "}
                or{" "}
                <Link href="/login?mode=signup" className="font-semibold text-emerald-700 hover:underline">
                  create an account
                </Link>
                , then open this invite link again.
              </p>
            </div>
          )}
          {joined && (
            <div className="space-y-4">
              <Notice tone="info">You have joined the team.</Notice>
              <Link href="/overview" className={`${buttonClass} w-full`}>
                Go to your dashboard
              </Link>
            </div>
          )}
        </Card>
      </div>
    </main>
  );
}
