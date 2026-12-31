"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert, Badge } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import type { Team } from "@/lib/employer";
import { formatDate } from "@/lib/format";

const CODES: Record<string, string> = {
  last_owner: "errLastOwner",
  too_many_invites: "errTooManyInvites",
  already_member: "errAlreadyMember",
};

export function TeamManager({ team, selfId }: { team: Team; selfId: string }) {
  const t = useTranslations("employerArea");
  const te = useTranslations("errors");
  const tv = useTranslations("validation");
  const locale = useLocale();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<string | null>(null);
  const [revoked, setRevoked] = useState<string[]>([]);
  const [removed, setRemoved] = useState<string[]>([]);

  function explain(err: unknown) {
    if (err instanceof ApiError && CODES[err.code]) return t(CODES[err.code] as "errLastOwner");
    if (err instanceof ApiError && err.status === 429) return te("rateLimited");
    return te("generic");
  }

  async function run(key: string, fn: () => Promise<void>) {
    setBusy(key);
    setError(null);
    try {
      await fn();
      router.refresh();
    } catch (err) {
      setError(explain(err));
    } finally {
      setBusy(null);
    }
  }

  async function invite(event: FormEvent) {
    event.preventDefault();
    const value = email.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
      setEmailError(tv("emailInvalid"));
      return;
    }
    setEmailError(null);
    setNotice(null);
    await run("invite", async () => {
      await apiFetch("/employer/team/invites", { method: "POST", json: { email: value } });
      setNotice(t("inviteSent", { email: value }));
      setEmail("");
    });
  }

  const members = team.members.filter((m) => !removed.includes(m.user_id));
  const invites = team.invites.filter((i) => !revoked.includes(i.id));
  return (
    <div className="space-y-8">
      {error && <Alert>{error}</Alert>}
      <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
        {members.map((m) => (
          <li key={m.user_id} className="space-y-3 px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-medium">{m.name} {m.user_id === selfId && <span className="text-sm font-normal text-muted">({t("you")})</span>}</p>
                <p className="text-sm text-muted">{m.email}{m.title ? ` · ${m.title}` : ""}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={m.is_owner ? "blue" : "neutral"}>{m.is_owner ? t("owner") : t("recruiter")}</Badge>
                {team.is_owner && !m.is_owner && (
                  <Button type="button" variant="ghost" size="sm" loading={busy === `own-${m.user_id}`}
                    onClick={() => run(`own-${m.user_id}`, async () => void (await apiFetch(`/employer/team/${m.user_id}/owner`, { method: "POST" })))}>
                    {t("makeOwner")}
                  </Button>
                )}
                {team.is_owner && m.user_id !== selfId && (
                  <Button type="button" variant="secondary" size="sm" aria-label={`${t("remove")} ${m.name}`} onClick={() => setConfirm(m.user_id)}>{t("remove")}</Button>
                )}
              </div>
            </div>
            {confirm === m.user_id && (
              <div className="space-y-3 rounded-md bg-danger/5 p-3 ring-1 ring-danger/20">
                <p className="text-sm">{t("removeConfirm", { name: m.name })}</p>
                <Button type="button" variant="danger" size="sm" loading={busy === `rm-${m.user_id}`}
                  onClick={() => run(`rm-${m.user_id}`, async () => {
                    await apiFetch(`/employer/team/${m.user_id}`, { method: "DELETE" });
                    setRemoved((r) => [...r, m.user_id]);
                    setConfirm(null);
                  })}>
                  {t("removeYes")}
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>

      {team.is_owner ? (
        <>
          <form onSubmit={invite} noValidate className="space-y-4 rounded-[var(--radius-panel)] p-5 ring-1 ring-line">
            <h2 className="font-semibold">{t("inviteTitle")}</h2>
            {notice && <Alert tone="success">{notice}</Alert>}
            <Field label={t("inviteEmail")} error={emailError ?? undefined}>
              {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!emailError} type="email" autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />}
            </Field>
            <Button type="submit" loading={busy === "invite"}>{t("sendInvite")}</Button>
          </form>
          {invites.length > 0 && (
            <section>
              <h2 className="mb-3 font-semibold">{t("pendingTitle")}</h2>
              <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
                {invites.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                    <span>{i.email} <span className="text-muted">· {t("inviteExpires", { date: formatDate(i.expires_at, locale) })}</span></span>
                    <Button type="button" variant="ghost" size="sm" loading={busy === `rv-${i.id}`}
                      onClick={() => run(`rv-${i.id}`, async () => {
                        await apiFetch(`/employer/team/invites/${i.id}`, { method: "DELETE" });
                        setRevoked((r) => [...r, i.id]);
                      })}>
                      {t("revoke")}
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      ) : (
        <p className="text-sm text-muted">{t("ownersOnly")}</p>
      )}
    </div>
  );
}
