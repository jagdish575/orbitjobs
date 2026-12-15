import { BadgeCheck, Globe } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CompanyLogo, JobList } from "@/components/jobs/job-row";
import { Container, EmptyState } from "@/components/ui/misc";
import { countryName } from "@/lib/format";
import { serverApiOrNull } from "@/lib/server-api";
import type { CompanyDetail } from "@/lib/types";

type Props = { params: Promise<{ locale: string; slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, locale } = await params;
  const data = await serverApiOrNull<CompanyDetail>(`/companies/${encodeURIComponent(slug)}`);
  return data ? { title: data.company.name, description: data.description?.slice(0, 160), alternates: { canonical: `/${locale}/companies/${data.company.slug}` } } : {};
}

export default async function CompanyPage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const data = await serverApiOrNull<CompanyDetail>(`/companies/${encodeURIComponent(slug)}`);
  if (!data) notFound();
  const t = await getTranslations("companies");
  const { company } = data;
  const safeWebsite = data.website && /^https?:\/\//i.test(data.website) ? data.website : null;

  return (
    <Container className="py-10">
      <header className="flex flex-wrap items-center gap-5">
        <CompanyLogo name={company.name} url={company.logo_url} size="size-20" />
        <div>
          <h1 className="flex items-center gap-2 text-3xl font-semibold tracking-[-0.025em]">
            {company.name}
            {company.verification_status === "verified" && <BadgeCheck className="size-6 text-electric" aria-label={t("verified")} />}
          </h1>
          <p className="mt-1 text-muted">{[company.industry, company.city, countryName(company.country, locale)].filter(Boolean).join(" · ")}</p>
          {safeWebsite && (
            <a href={safeWebsite} rel="noopener nofollow ugc" target="_blank" className="mt-2 inline-flex items-center gap-1.5 text-sm font-medium text-electric hover:underline">
              <Globe className="size-4" aria-hidden />{new URL(safeWebsite).hostname}
            </a>
          )}
        </div>
      </header>
      {data.description && <p className="mt-8 max-w-prose whitespace-pre-line leading-7 text-ink/85">{data.description}</p>}
      <section className="mt-12" aria-labelledby="open-jobs">
        <h2 id="open-jobs" className="text-xl font-semibold">{t("openJobs")} <span className="tabular text-subtle">({company.active_jobs})</span></h2>
        <div className="mt-4">{data.jobs.length ? <JobList jobs={data.jobs} /> : <EmptyState title={t("noJobs")} />}</div>
      </section>
    </Container>
  );
}
