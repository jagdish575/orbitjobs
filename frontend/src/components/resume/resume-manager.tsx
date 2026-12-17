"use client";

import { Download, Star, Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Button, buttonClass } from "@/components/ui/button";
import { Badge } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import type { Extraction, Resume } from "@/lib/candidate";
import { formatDate } from "@/lib/format";
import { ResumeUpload } from "./resume-upload";
import { ReviewForm } from "./review-form";

export function ResumeManager({ initial }: { initial: Resume[] }) {
  const t = useTranslations("resume");
  const locale = useLocale();
  const [resumes, setResumes] = useState(initial);
  const [review, setReview] = useState<Extraction | null>(null);
  const [savedProfile, setSavedProfile] = useState(false);

  const refresh = async () => setResumes(await apiFetch<Resume[]>("/candidate/resumes"));

  async function openReview(id: string) {
    setSavedProfile(false);
    setReview(await apiFetch<Extraction>(`/candidate/resumes/${id}/extraction`));
  }

  async function makePrimary(id: string) {
    await apiFetch(`/candidate/resumes/${id}`, { method: "PATCH", json: { is_primary: true } });
    await refresh();
  }

  async function remove(resume: Resume) {
    if (!window.confirm(t("deleteConfirm", { name: resume.original_name }))) return;
    await apiFetch(`/candidate/resumes/${resume.id}`, { method: "DELETE" });
    if (review?.resume_id === resume.id) setReview(null);
    await refresh();
  }

  return (
    <div className="space-y-10">
      <div className="space-y-3">
        <p className="max-w-prose text-muted">{t("intro")}</p>
        <ResumeUpload onUploaded={async ({ extraction }) => { setSavedProfile(false); setReview(extraction); await refresh(); }} />
        <p className="text-xs text-subtle">{t("privacyNote")}</p>
      </div>

      {review && review.status === "pending" && (
        <ReviewForm key={review.resume_id} extraction={review} onDone={async (profile) => { setReview(null); setSavedProfile(Boolean(profile)); await refresh(); }} />
      )}
      {savedProfile && (
        <p role="status" className="font-medium text-success">
          {t("saved")} <Link href="/candidate/profile" className="ms-2 text-electric underline">{t("viewProfile")}</Link>
        </p>
      )}

      <section>
        <h2 className="text-lg font-semibold">{t("yourResumes")}</h2>
        {resumes.length === 0 ? (
          <p className="mt-3 text-sm text-muted">{t("empty")}</p>
        ) : (
          <ul className="mt-4 divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
            {resumes.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-3 p-4">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{r.original_name}</p>
                  <p className="text-xs text-subtle">{t("uploadedOn", { date: formatDate(r.created_at, locale) })}</p>
                </div>
                {r.is_primary && <Badge tone="success">{t("primary")}</Badge>}
                {r.scan_status === "skipped" && <Badge tone="warning">{t("notScannedBadge")}</Badge>}
                {r.review_pending && <Button type="button" variant="ghost" size="sm" onClick={() => openReview(r.id)}>{t("review")}</Button>}
                {!r.is_primary && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => makePrimary(r.id)}>
                    <Star className="size-4" aria-hidden />{t("makePrimary")}
                  </Button>
                )}
                <a href={`/api/candidate/resumes/${r.id}/file`} className={buttonClass("ghost", "sm")}>
                  <Download className="size-4" aria-hidden />{t("download")}
                </a>
                <Button type="button" variant="ghost" size="sm" onClick={() => remove(r)} aria-label={`${t("delete")} ${r.original_name}`}>
                  <Trash2 className="size-4" aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
