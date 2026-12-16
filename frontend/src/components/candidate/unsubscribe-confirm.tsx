"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";

const KINDS = ["job_alert", "digest_daily", "digest_weekly", "profile_reminder"] as const;
type Kind = (typeof KINDS)[number];

export function UnsubscribeConfirm({ token }: { token: string }) {
  const t = useTranslations("unsubscribe");
  const [kind, setKind] = useState<Kind | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "done" | "invalid">("loading");
  const [busy, setBusy] = useState(false);
  const q = `?token=${encodeURIComponent(token)}`;

  useEffect(() => {
    apiFetch<{ kind: string }>(`/email/unsubscribe${q}`)
      .then((r) => {
        if ((KINDS as readonly string[]).includes(r.kind)) {
          setKind(r.kind as Kind);
          setState("ready");
        } else setState("invalid");
      })
      .catch(() => setState("invalid"));
  }, [q]);

  async function confirm() {
    setBusy(true);
    try {
      await apiFetch(`/email/unsubscribe${q}`, { method: "POST" });
      setState("done");
    } catch {
      setState("invalid");
    } finally {
      setBusy(false);
    }
  }

  if (state === "invalid" || !token) return <Alert>{t("invalid")}</Alert>;
  if (state === "loading" || !kind) return null;
  return (
    <div className="space-y-4">
      {state === "done" ? (
        <p role="status" className="font-medium text-success">{t(`done.${kind}`)}</p>
      ) : (
        <>
          <p>{t("intro")}</p>
          <p className="font-medium">{t(`kinds.${kind}`)}</p>
          <Button type="button" loading={busy} onClick={confirm}>{t("confirm")}</Button>
        </>
      )}
      <p><Link href="/candidate/settings" className="text-sm text-electric hover:underline">{t("manage")}</Link></p>
    </div>
  );
}
