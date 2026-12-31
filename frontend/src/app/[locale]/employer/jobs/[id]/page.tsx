import { notFound } from "next/navigation";
import { requireRole } from "@/lib/guard";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CloseJob, JobForm } from "@/components/employer/job-form";
import { JobStatusBadge, JobStatusNote } from "@/components/employer/job-status";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { Link } from "@/i18n/navigation";
import { type EmployerJob, LIVE } from "@/lib/employer";
import { serverApi, serverApiOrNull } from "@/lib/server-api";
import type { Category } from "@/lib/types";

export default async function EditJobPage({ params, searchParams }: { params: Promise<{ locale: string; id: string }>; searchParams: Promise<{ saved?: string }> }) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  await requireRole("employer", locale, "/employer/jobs");
  if (!/^[0-9a-f-]{36}$/i.test(id)) notFound();
  const t = await getTranslations("employerArea");
  const [job, categories, { saved }] = await Promise.all([
    serverApiOrNull<EmployerJob>(`/employer/jobs/${id}`),
    serverApi<Category[]>("/categories").catch(() => [] as Category[]),
    searchParams,
  ]);
  if (!job) notFound();
  const live = LIVE.includes(job.status);
  return (
    <AreaShell title={t("editTitle")} nav={<EmployerNav current="/employer/jobs" />}>
      <div className="max-w-2xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="flex items-center gap-2 font-medium">{job.title} <JobStatusBadge status={job.status} /></p>
          <div className="flex gap-2">
            {live && <Link href={`/jobs/${job.slug}`} className="text-sm font-medium text-electric hover:underline">{t("viewListing")}</Link>}
          </div>
        </div>
        {saved && <p className="text-sm font-medium text-success">{t("savedTitle")}</p>}
        <JobStatusNote status={job.status} reason={job.review_reason} />
        <JobForm job={job} categories={categories} />
        {job.status !== "closed" && job.status !== "rejected" && <CloseJob id={job.id} />}
      </div>
    </AreaShell>
  );
}
