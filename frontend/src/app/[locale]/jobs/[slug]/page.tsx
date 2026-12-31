import { ArrowLeft, MapPin } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { MatchPanelLoader } from "@/components/candidate/match-panel";
import { RecordView } from "@/components/candidate/record-view";
import { SaveButton } from "@/components/candidate/save-button";
import { TrackApplication } from "@/components/candidate/track-application";
import { ApplyButton } from "@/components/jobs/apply-button";
import { PageViewBeacon } from "@/components/jobs/page-view-beacon";
import type { Application, SavedItem } from "@/lib/candidate";
import { CompanyLogo } from "@/components/jobs/job-row";
import { Alert, Badge } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { countryName, formatDate, formatSalaryRange } from "@/lib/format";
import { getMe, serverApi, serverApiOrNull } from "@/lib/server-api";
import type { JobDetail } from "@/lib/types";

type Props = { params: Promise<{ locale: string; slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, locale } = await params;
  const job = await serverApiOrNull<JobDetail>(`/jobs/${encodeURIComponent(slug)}`);
  if (!job) return {};
  const open = job.status === "active" || job.status === "verified";
  return {
    title: `${job.title} · ${job.company.name}`,
    description: (job.description ?? "").slice(0, 160),
    alternates: { canonical: `/${locale}/jobs/${job.slug}` },
    robots: open ? undefined : { index: false, follow: true },
  };
}

export default async function JobPage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const job = await serverApiOrNull<JobDetail>(`/jobs/${encodeURIComponent(slug)}`);
  if (!job) notFound();
  const t = await getTranslations("jobs");
  const tj = await getTranslations("jobEnums");
  const tc = await getTranslations("categories");
  const salary = formatSalaryRange(job.salary, locale);
  const open = job.status === "active" || job.status === "verified";
  const me = await getMe();
  const isCandidate = Boolean(me?.roles.includes("candidate") && me.email_verified);
  const [saved, applications] = isCandidate
    ? await Promise.all([
        serverApi<{ items: SavedItem[] }>("/candidate/saved").catch(() => ({ items: [] })),
        serverApi<{ items: Application[] }>("/candidate/applications").catch(() => ({ items: [] })),
      ])
    : [{ items: [] }, { items: [] }];
  const isSaved = saved.items.some((s) => s.slug === job.slug);
  const tracked = applications.items.find((a) => a.job.slug === job.slug)?.status ?? null;
  const exp =
    job.experience_min != null && job.experience_max != null ? t("expRange", { min: job.experience_min, max: job.experience_max })
    : job.experience_min != null ? t("expMin", { min: job.experience_min })
    : job.experience_max != null ? t("expMax", { max: job.experience_max }) : null;

  const facts: [string, React.ReactNode][] = [
    [t("salary"), salary ? <span className="tabular">{salary} {job.salary?.period && tj(`period.${job.salary.period}`)}</span> : t("notPublished")],
    ...(job.employment_type ? [[t("employment"), tj(`employment.${job.employment_type}`)] as [string, string]] : []),
    ...(job.workplace_type ? [[t("workplace"), tj(`workplace.${job.workplace_type}`)] as [string, string]] : []),
    ...(exp ? [[t("experience"), exp] as [string, string]] : []),
    ...(job.seniority ? [[t("seniority"), job.seniority] as [string, string]] : []),
    ...(job.category ? [[t("category"), tc(job.category)] as [string, string]] : []),
    [t("status"), <Badge key="s" tone={open ? "success" : "warning"}>{t(`statusValues.${job.status}`)}</Badge>],
    ...(job.source_domain ? [[t("source"), job.source_domain] as [string, string]] : []),
    [t("firstSeen"), formatDate(job.first_discovered_at, locale)],
    [t("lastVerified"), job.last_verified_at ? formatDate(job.last_verified_at, locale) : t("notYetVerified")],
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <Link href="/jobs" className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4 rtl:rotate-180" aria-hidden />{t("back")}</Link>

      {!open && <div className="mt-6"><Alert tone="info">{job.status === "closed" ? t("closedBanner") : t("expiredBanner")}</Alert></div>}

      <header className="mt-6 flex flex-wrap items-start gap-5">
        <CompanyLogo name={job.company.name} url={job.company.logo_url} size="size-16" />
        <div className="min-w-0 flex-1">
          <h1 className="text-3xl font-semibold tracking-[-0.025em] sm:text-4xl">{job.title}</h1>
          <p className="mt-2 text-lg text-muted">
            <Link href={`/companies/${job.company.slug}`} className="font-medium text-ink hover:text-electric">{job.company.name}</Link>
            {(job.location_text || job.country) && <span className="ms-3 inline-flex items-center gap-1 text-[15px]"><MapPin className="size-4" aria-hidden />{job.location_text ?? countryName(job.country, locale)}</span>}
          </p>
        </div>
      </header>

      <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_20rem]">
        <article>
          <h2 className="text-lg font-semibold">{t("originalDescription")}</h2>
          <p className="mt-1 text-xs text-subtle">{t("notTranslated")}</p>
          <div lang={job.description_lang ?? undefined} dir="auto" className="mt-5 max-w-prose whitespace-pre-line text-[15.5px] leading-7 text-ink/90">
            {job.description}
          </div>
          {job.skills.length > 0 && (
            <div className="mt-8">
              <h2 className="text-sm font-semibold">{t("skills")}</h2>
              <ul className="mt-3 flex flex-wrap gap-2">{job.skills.map((s) => <li key={s}><Badge>{s}</Badge></li>)}</ul>
            </div>
          )}
        </article>

        <aside className="space-y-5 lg:sticky lg:top-24 lg:self-start">
          <div className="rounded-[var(--radius-panel)] p-5 ring-1 ring-line">
            {open && job.application_domain ? (
              <>
                {isCandidate
                  ? <TrackApplication slug={job.slug} domain={job.application_domain} initialStatus={tracked} />
                  : <ApplyButton slug={job.slug} domain={job.application_domain} className="w-full" />}
                <p className="mt-3 text-xs text-subtle">{t("applyNote")}</p>
              </>
            ) : (
              <p className="text-sm text-muted">{t("noApply")}</p>
            )}
            {isCandidate && open && <div className="mt-4"><SaveButton slug={job.slug} initial={isSaved} /></div>}
          </div>
          {isCandidate && <><MatchPanelLoader slug={job.slug} /><RecordView slug={job.slug} /></>}
          {(job.status === "active" || job.status === "verified") && <PageViewBeacon slug={job.slug} />}
          <dl className="divide-y divide-line rounded-[var(--radius-panel)] px-5 ring-1 ring-line">
            {facts.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4 py-3 text-sm">
                <dt className="text-muted">{k}</dt>
                <dd className="text-end font-medium">{v}</dd>
              </div>
            ))}
          </dl>
        </aside>
      </div>
    </div>
  );
}
