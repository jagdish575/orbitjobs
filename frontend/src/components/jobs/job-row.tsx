import { Building2, MapPin } from "lucide-react";
import type { ReactNode } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Badge } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { formatSalaryRange, relativeTime } from "@/lib/format";
import type { JobCard } from "@/lib/types";

export function CompanyLogo({ name, url, size = "size-11" }: { name: string; url: string | null; size?: string }) {
  if (url) {
    // eslint-disable-next-line @next/next/no-img-element -- served by our media endpoint, already resized WebP
    return <img src={url} alt="" className={`${size} shrink-0 rounded-[10px] bg-white object-contain ring-1 ring-line`} loading="lazy" />;
  }
  return (
    <span className={`${size} grid shrink-0 place-items-center rounded-[10px] bg-mist text-sm font-semibold text-muted ring-1 ring-line`} aria-hidden>
      {name.trim().charAt(0).toUpperCase() || <Building2 className="size-4" />}
    </span>
  );
}

export function JobRow({ job, extra }: { job: JobCard; extra?: ReactNode }) {
  const t = useTranslations("jobEnums");
  const locale = useLocale();
  const salary = formatSalaryRange(job.salary, locale);

  return (
    <li className="group relative flex gap-4 py-5">
      <CompanyLogo name={job.company.name} url={job.company.logo_url} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h3 className="text-[17px] font-semibold tracking-[-0.01em] text-ink">
            <Link href={`/jobs/${job.slug}`} className="after:absolute after:inset-0 group-hover:text-electric">
              {job.title}
            </Link>
          </h3>
          {job.posted_at && <span className="text-sm text-subtle">{relativeTime(job.posted_at, locale)}</span>}
        </div>
        <p className="mt-0.5 text-[15px] text-muted">{job.company.name}</p>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-muted">
          {job.location_text && (
            <span className="inline-flex items-center gap-1">
              <MapPin className="size-3.5 text-subtle" aria-hidden />
              {job.location_text}
            </span>
          )}
          {job.workplace_type && <Badge tone={job.workplace_type === "remote" ? "blue" : "neutral"}>{t(`workplace.${job.workplace_type}`)}</Badge>}
          {job.employment_type && <Badge>{t(`employment.${job.employment_type}`)}</Badge>}
          {salary && (
            <span data-testid="salary" className="tabular font-medium text-ink">
              {salary} {job.salary?.period && <span className="font-normal text-subtle">{t(`period.${job.salary.period}`)}</span>}
            </span>
          )}
        </div>
        {extra && <div className="mt-3 flex flex-wrap items-center gap-2">{extra}</div>}
      </div>
    </li>
  );
}

export function JobList({ jobs }: { jobs: JobCard[] }) {
  return <ul className="divide-y divide-line">{jobs.map((job) => <JobRow key={job.slug} job={job} />)}</ul>;
}
