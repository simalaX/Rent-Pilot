"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { Notice, buttonClass, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function ResetPasswordPage() {
  const [token, setToken] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setToken(new URLSearchParams(window.location.search).get("token"));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (!token) {
      setError("This password reset link is invalid or has expired.");
      return;
    }

    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      const result = await api<{ message: string }>("/auth/password-reset/confirm", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      });
      setInfo(result.message);
      setToken(null);
      setPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update your password");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-5">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card sm:p-8">
        <h1 className="text-xl font-semibold text-navy-950">Reset your password</h1>
        <p className="mb-6 mt-1 text-sm text-slate-500">Choose a new password for your RentPilot account.</p>
        {error && <div className="mb-4"><Notice>{error}</Notice></div>}
        {info && <div className="mb-4"><Notice tone="info">{info}</Notice></div>}
        {token && !info ? (
          <form onSubmit={submit} className="space-y-3">
            <input
              required
              minLength={8}
              type="password"
              autoComplete="new-password"
              placeholder="New password"
              className={inputClass}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <input
              required
              minLength={8}
              type="password"
              autoComplete="new-password"
              placeholder="Confirm new password"
              className={inputClass}
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
            />
            <button type="submit" disabled={busy} className={`${buttonClass} w-full`}>
              Update password
            </button>
          </form>
        ) : !info ? (
          <Notice>
            This password reset link is invalid or has expired. Request a new one from the{" "}
            <Link href="/login" className="font-medium underline">sign-in page</Link>.
          </Notice>
        ) : (
          <Link href="/login" className="text-sm font-medium text-emerald-700 hover:underline">
            Return to sign in
          </Link>
        )}
      </div>
    </div>
  );
}
