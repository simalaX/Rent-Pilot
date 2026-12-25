"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { API_URL } from "@/lib/config";
import { Notice, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [resetMode, setResetMode] = useState(false);
  const [authMode, setAuthMode] = useState<"signin" | "signup">("signin");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("mode") === "signup") {
      setAuthMode("signup");
    }
    const authError = params.get("error");
    if (authError === "google_not_configured") {
      setError("Google sign-in is not configured on the backend yet.");
    } else if (authError) {
      setError("Google sign-in could not be completed. Please try again.");
    }
  }, []);

  async function submit(mode: "signin" | "signup") {
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      await api(mode === "signin" ? "/auth/login" : "/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      router.replace("/overview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not authenticate");
    } finally {
      setBusy(false);
    }
  }

  function signInWithGoogle() {
    setBusy(true);
    setError(null);
    setInfo(null);
    window.location.assign(`${API_URL}/api/v1/auth/google`);
  }

  async function sendPasswordReset() {
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      const result = await api<{ message: string }>("/auth/password-reset", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setInfo(result.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send password reset email");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (resetMode) void sendPasswordReset();
    else void submit(authMode);
  }

  return (
    <div className="grid min-h-screen bg-slate-50 lg:grid-cols-[minmax(320px,0.78fr)_minmax(480px,1.22fr)]">
      <aside className="hidden flex-col justify-between bg-navy-950 px-12 py-10 text-white lg:flex">
        <Link href="/" className="flex items-center gap-3 text-lg font-semibold">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500 text-navy-950">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
              <path d="M3 21h18M5 21V9l7-5 7 5v12M9 21v-6h6v6M8 10h8" />
            </svg>
          </span>
          RentPilot
        </Link>
        <div className="max-w-md">
          <p className="mb-4 text-sm font-semibold text-emerald-400">Property management, simplified</p>
          <h2 className="text-4xl font-semibold leading-tight tracking-tight">Know exactly where every rent payment stands.</h2>
        </div>
        <p className="text-sm text-slate-400">Track tenants, rent collections and arrears in one workspace.</p>
      </aside>
      <main className="flex items-center justify-center p-5 sm:p-8">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card sm:p-8">
        <Link href="/" className="mb-6 inline-flex items-center gap-2 text-lg font-semibold text-navy-950 lg:hidden">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500 text-sm text-navy-950">R</span>
          RentPilot
        </Link>
        <h1 className="text-xl font-semibold">
          {resetMode ? "Reset your password" : authMode === "signup" ? "Create your RentPilot account" : "Sign in to RentPilot"}
        </h1>
        <p className="mb-6 mt-1 text-sm text-slate-500">Manage rent, tenants and properties.</p>
        {error && <div className="mb-4"><Notice>{error}</Notice></div>}
        {info && <div className="mb-4"><Notice tone="info">{info}</Notice></div>}
        <form onSubmit={onSubmit} className="space-y-3">
          <input
            required
            type="email"
            placeholder="Email"
            className={inputClass}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          {!resetMode && (
            <input
              required
              minLength={8}
              type="password"
              placeholder="Password"
              className={inputClass}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          )}
          <button type="submit" disabled={busy || !email || (!resetMode && !password)} className={`${buttonClass} w-full`}>
            {resetMode ? "Send reset link" : authMode === "signup" ? "Create account" : "Sign in"}
          </button>
          {!resetMode && (
            <>
              <div className="flex items-center gap-3 py-1">
                <div className="h-px flex-1 bg-slate-200" />
                <span className="text-xs text-slate-400">or</span>
                <div className="h-px flex-1 bg-slate-200" />
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={() => void signInWithGoogle()}
                className={`${secondaryButtonClass} flex w-full items-center justify-center gap-2`}
              >
                <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
                  <path fill="#4285F4" d="M17.64 9.205c0-.638-.057-1.252-.164-1.841H9v3.482h4.844a4.14 4.14 0 0 1-1.797 2.716v2.258h2.909c1.702-1.568 2.684-3.878 2.684-6.615Z"/>
                  <path fill="#34A853" d="M9 18c2.43 0 4.467-.806 5.956-2.18l-2.909-2.258c-.806.54-1.836.86-3.047.86-2.344 0-4.328-1.584-5.036-3.71H.956v2.332A9 9 0 0 0 9 18Z"/>
                  <path fill="#FBBC05" d="M3.964 10.712A5.41 5.41 0 0 1 3.682 9c0-.594.102-1.17.282-1.712V4.956H.956A9 9 0 0 0 0 9c0 1.452.348 2.827.956 4.044l3.008-2.332Z"/>
                  <path fill="#EA4335" d="M9 3.58c1.321 0 2.507.455 3.44 1.346l2.581-2.581C13.463.892 11.426 0 9 0A9 9 0 0 0 .956 4.956l3.008 2.332C4.672 5.164 6.656 3.58 9 3.58Z"/>
                </svg>
                Continue with Google
              </button>
            </>
          )}
          {!resetMode && authMode === "signin" ? (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setError(null);
                  setInfo(null);
                  setResetMode(true);
                }}
                className="w-full py-2 text-sm text-emerald-700 hover:underline"
              >
                Forgot password?
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setAuthMode("signup")}
                className={`${secondaryButtonClass} w-full`}
              >
                Create an account
              </button>
            </>
          ) : !resetMode && authMode === "signup" ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => setAuthMode("signin")}
              className={`${secondaryButtonClass} w-full`}
            >
              Already have an account? Sign in
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setError(null);
                setInfo(null);
                setResetMode(false);
              }}
              className={`${secondaryButtonClass} w-full`}
            >
              Back to sign in
            </button>
          )}
        </form>
      </div>
      </main>
    </div>
  );
}
