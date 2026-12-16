"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";

/** The one place the weekly digest is offered: it is off until the candidate turns it on. */
export function DigestCard() {
  const t = useTranslations("candidateArea");
  const [on, setOn] = useState(false);
  const [busy, setBusy] = useState(false);

  async function enable() {
    setBusy(true);
    try {
      await apiFetch("/candidate/notifications", { method: "PUT", json: { digest: "weekly" } });
      setOn(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-[var(--radius-panel)] bg-mist p-6">
      <h2 className="font-semibold">{t("digestTitle")}</h2>
      {on ? (
        <p role="status" className="mt-2 text-[15px] text-success">{t("digestOn")}</p>
      ) : (
        <>
          <p className="mt-2 text-[15px] leading-6 text-muted">{t("digestBody")}</p>
          <Button type="button" className="mt-4" loading={busy} onClick={enable}>{t("digestCta")}</Button>
        </>
      )}
    </section>
  );
}
