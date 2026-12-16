"use client";

import { ExternalLink } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button, buttonClass } from "@/components/ui/button";
import { Select } from "@/components/ui/field";
import { apiFetch } from "@/lib/api";
import { APPLICATION_STATUSES, type ApplicationStatus } from "@/lib/candidate";

/** The Apply link for signed-in candidates. Applying happens on the employer's site, so we only
 *  ask afterwards whether to record it; nothing is tracked automatically. */
export function TrackApplication({ slug, domain, initialStatus }: { slug: string; domain: string; initialStatus: ApplicationStatus | null }) {
  const t = useTranslations("candidateArea");
  const tj = useTranslations("jobs");
  const [clicked, setClicked] = useState(false);
  const [status, setStatus] = useState<ApplicationStatus | null>(initialStatus);
  const [busy, setBusy] = useState(false);

  async function record(next: ApplicationStatus) {
    setBusy(true);
    try {
      await apiFetch(`/candidate/applications/${encodeURIComponent(slug)}`, { method: "PUT", json: { status: next } });
      setStatus(next);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <a href={`/api/jobs/${encodeURIComponent(slug)}/apply`} target="_blank" rel="noopener nofollow" onClick={() => setClicked(true)} className={buttonClass("primary", "lg", "w-full")}>
        {tj("applyOn", { domain })}
        <ExternalLink className="size-4" aria-hidden />
      </a>
      {status ? (
        <label className="block text-sm">
          <span className="mb-1 block font-medium">{t("statusLabel")}</span>
          <Select aria-label={t("statusLabel")} value={status} disabled={busy} onChange={(e) => record(e.target.value as ApplicationStatus)}>
            {APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
          </Select>
        </label>
      ) : clicked ? (
        <div className="flex items-center justify-between gap-3 rounded-[var(--radius-control)] bg-mist px-3 py-2 text-sm">
          <span>{t("applyQuestion")}</span>
          <Button type="button" size="sm" variant="secondary" loading={busy} onClick={() => record("applied")}>{t("trackIt")}</Button>
        </div>
      ) : null}
    </div>
  );
}
