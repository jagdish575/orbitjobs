import { getTranslations, setRequestLocale } from "next-intl/server";
import { requireRole } from "@/lib/guard";
import { JobStatusBadge } from "@/components/employer/job-status";
import { ReasonText } from "@/components/employer/reason-text";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import type { EmployerJob } from "@/lib/employer";
import { formatDate } from "@/lib/format";
import { serverApi } from "@/lib/server-api";

export default async function EmployerJobsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await requireRole("employer", locale, "/employer/jobs");
  const t = await getTranslations("employerArea");
  const data = await serverApi<{ items: EmployerJob[]; total: number }>("/employer/jobs?page_size=100");
  return (
    <AreaShell title={t("jobsTitle")} nav={<EmployerNav current="/employer/jobs" />}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <p className="text-[15px] text-muted">{t("jobsIntro")}</p>
        <Link href="/employer/jobs/new" className={buttonClass("primary")}>{t("postJob")}</Link>
      </div>
      {data.items.length === 0 ? (
        <EmptyState title={t("noJobs")} body={t("noJobsBody")} action={<Link href="/employer/jobs/new" className={buttonClass("primary")}>{t("postJob")}</Link>} />
      ) : (
        <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
          {data.items.map((j) => (
            <li key={j.id} className="px-4 py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Link href={`/employer/jobs/${j.id}`} className="font-medium text-electric hover:underline">{j.title}</Link>
                <JobStatusBadge status={j.status} />
              </div>
              <p className="mt-1 text-sm text-muted">
                {t("colPublished")}: {j.published_at ? formatDate(j.published_at, locale) : "—"} · {t("colExpires")}: {j.expires_at ? formatDate(j.expires_at, locale) : "—"}
              </p>
              <ReasonText reason={j.review_reason} />
            </li>
          ))}
        </ul>
      )}
    </AreaShell>
  );
}
