"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useBusiness } from "@/lib/business-context";
import { useApi } from "@/lib/use-api";
import type { Invite, Member, PaymentSettings } from "@/lib/types";
import { Card, EmptyState, Notice, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";

type Message = { tone: "error" | "info"; text: string } | null;

export default function SettingsPage() {
  const { active } = useBusiness();
  const base = active ? `/businesses/${active.id}` : null;
  const isOwner = active?.role === "owner";
  const settings = useApi<PaymentSettings>(base && isOwner ? `${base}/payment-settings` : null);
  const members = useApi<Member[]>(base && isOwner ? `${base}/members` : null);

  const [paybill, setPaybill] = useState("");
  const [till, setTill] = useState("");
  const [accountName, setAccountName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [invite, setInvite] = useState<Invite | null>(null);
  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!settings.data) return;
    setPaybill(settings.data.paybill_number ?? "");
    setTill(settings.data.till_number ?? "");
    setAccountName(settings.data.payment_account_name ?? "");
  }, [settings.data]);

  if (!active) return null;

  const header = (
    <div>
      <p className="text-sm font-medium text-emerald-600">Account</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy-950">Settings</h1>
    </div>
  );

  if (!isOwner) {
    return (
      <div className="space-y-6">
        {header}
        <Notice tone="info">Only the business owner can change payment details and manage the team.</Notice>
      </div>
    );
  }

  async function saveSettings(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await api(`${base}/payment-settings`, {
        method: "PUT",
        body: JSON.stringify({
          paybill_number: paybill.trim() || null,
          till_number: till.trim() || null,
          payment_account_name: accountName.trim() || null,
        }),
      });
      setMessage({ tone: "info", text: "Payment details saved. Tenants will see them on their payment page." });
      await settings.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not save payment details" });
    } finally {
      setBusy(false);
    }
  }

  async function sendInvite(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    setInvite(null);
    try {
      const created = await api<Invite>(`${base}/invites`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail.trim() }),
      });
      setInvite(created);
      setInviteEmail("");
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not create the invite" });
    } finally {
      setBusy(false);
    }
  }

  async function removeMember(member: Member) {
    if (!window.confirm(`Remove ${member.email} from the team? They will lose access to this business.`)) return;
    setBusy(true);
    setMessage(null);
    try {
      await api(`${base}/members/${member.id}`, { method: "DELETE" });
      setMessage({ tone: "info", text: `${member.email} has been removed` });
      await members.reload();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Could not remove the member" });
    } finally {
      setBusy(false);
    }
  }

  function copyInvite() {
    if (!invite) return;
    navigator.clipboard.writeText(invite.invite_url).then(
      () => setMessage({ tone: "info", text: "Invite link copied" }),
      () => setMessage({ tone: "error", text: "Could not copy the link. Select it and copy it manually." }),
    );
  }

  return (
    <div className="space-y-6">
      {header}
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {settings.error && <Notice>{settings.error}</Notice>}
      {members.error && <Notice>{members.error}</Notice>}

      <Card title="M-Pesa collection details">
        <form onSubmit={saveSettings} className="grid gap-3 md:grid-cols-3">
          <input
            inputMode="numeric"
            placeholder="Paybill number (5 to 7 digits)"
            className={inputClass}
            value={paybill}
            onChange={(e) => setPaybill(e.target.value)}
          />
          <input
            inputMode="numeric"
            placeholder="Till number (5 to 7 digits)"
            className={inputClass}
            value={till}
            onChange={(e) => setTill(e.target.value)}
          />
          <input
            placeholder="Account name shown to tenants"
            className={inputClass}
            value={accountName}
            onChange={(e) => setAccountName(e.target.value)}
          />
          <button type="submit" disabled={busy} className={`${buttonClass} md:col-span-3`}>
            Save payment details
          </button>
        </form>
        <p className="mt-3 text-xs text-slate-500">
          Use a Paybill where you can. Tenants enter their account code as the account number, so payments match
          automatically. Till payments carry no account code and need to be matched by hand.
        </p>
      </Card>

      <Card title="Invite a manager">
        <form onSubmit={sendInvite} className="flex flex-wrap items-end gap-3">
          <input
            type="email"
            required
            placeholder="Manager's email address"
            className={`${inputClass} max-w-sm`}
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
          />
          <button type="submit" disabled={busy || !inviteEmail} className={buttonClass}>
            Create invite link
          </button>
        </form>
        {invite && (
          <div className="mt-4 space-y-3">
            <Notice tone="info">
              Send this link to {invite.email} only. It works once, for that email address, until{" "}
              {new Date(invite.expires_at).toLocaleDateString()}.
            </Notice>
            <div className="flex flex-wrap items-center gap-3">
              <code className="max-w-full break-all rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-700">
                {invite.invite_url}
              </code>
              <button type="button" onClick={copyInvite} className={secondaryButtonClass}>
                Copy link
              </button>
            </div>
          </div>
        )}
        <p className="mt-3 text-xs text-slate-500">
          Managers can add and remove tenants, create bills and record payments. Only you can change payment details and
          manage the team.
        </p>
      </Card>

      <Card title="Team">
        {members.data?.length === 0 && <EmptyState>No team members yet.</EmptyState>}
        {members.data && members.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Email</th>
                  <th className="pr-4">Name</th>
                  <th className="pr-4">Role</th>
                  <th />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {members.data.map((m) => (
                  <tr key={m.id}>
                    <td className="py-2 pr-4 font-medium text-slate-900">{m.email}</td>
                    <td className="pr-4">{m.name ?? "—"}</td>
                    <td className="pr-4 capitalize">{m.role}</td>
                    <td className="py-2 text-right">
                      {m.role !== "owner" && (
                        <button
                          disabled={busy}
                          onClick={() => void removeMember(m)}
                          className="text-sm font-medium text-red-700 hover:underline disabled:opacity-50"
                        >
                          Remove
                        </button>
                      )}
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
