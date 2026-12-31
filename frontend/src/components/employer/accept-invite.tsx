"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button, buttonClass } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";
import { Link, useRouter } from "@/i18n/navigation";
import { ApiError, apiFetch } from "@/lib/api";

const CODES: Record<string, string> = {
  invite_email_mismatch: "acceptMismatch",
  already_in_company: "acceptAlready",
  invalid_invite: "acceptInvalid",
  email_unverified: "acceptUnverified",
};

export function AcceptInvite({ token, signedIn }: { token: string; signedIn: boolean }) {
  const t = useTranslations("employerArea");
  const tn = useTranslations("nav");
  const te = useTranslations("errors");
  const router = useRouter();
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [error, setError] = useState<string | null>(null);

  if (!signedIn) {
    const next = `/team/accept?token=${encodeURIComponent(token)}`;
    return (
      <div className="space-y-4">
        <p className="text-[15px] text-muted">{t("acceptSignIn")}</p>
        <Link href={`/login?next=${encodeURIComponent(next)}`} className={buttonClass("primary")}>{tn("signIn")}</Link>
      </div>
    );
  }

  async function accept() {
    setState("busy");
    setError(null);
    try {
      await apiFetch("/employer/team/accept", { method: "POST", json: { token } });
      setState("done");
      router.refresh();
    } catch (err) {
      setState("idle");
      setError(err instanceof ApiError && CODES[err.code] ? t(CODES[err.code] as "acceptMismatch") : te("generic"));
    }
  }

  if (state === "done") {
    return (
      <div className="space-y-4">
        <Alert tone="success">{t("acceptDone")}</Alert>
        <Link href="/employer/dashboard" className={buttonClass("primary")}>{t("acceptGo")}</Link>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      <p className="text-[15px] text-muted">{t("acceptBody")}</p>
      {error && <Alert>{error}</Alert>}
      <Button type="button" size="lg" loading={state === "busy"} onClick={accept}>{t("acceptButton")}</Button>
    </div>
  );
}
