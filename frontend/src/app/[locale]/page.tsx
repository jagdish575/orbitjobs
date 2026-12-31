import { BadgeCheck, Copy, Globe2, MousePointerClick } from "lucide-react";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Hero } from "@/components/home/hero";
import { Newsletter } from "@/components/home/newsletter";
import { Section, SectionHeader } from "@/components/home/section";
import { StatsBand } from "@/components/home/stats-band";
import { CompanyLogo, JobList } from "@/components/jobs/job-row";
import { buttonClass } from "@/components/ui/button";
import { Alert, Container, EmptyState } from "@/components/ui/misc";
import { articles } from "@/content/resources";
import { Link } from "@/i18n/navigation";
import { serverApi } from "@/lib/server-api";
import type { Category, CompanyCard, JobCard, Page, Stats } from "@/lib/types";

async function load<T>(path: string): Promise<T | null> {
  try {
    return await serverApi<T>(path);
  } catch {
    return null;
  }
}

export default async function HomePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("home");
  const tc = await getTranslations("categories");
  const tn = await getTranslations("common");

  const [stats, categories, latest, remote, companies] = await Promise.all([
    load<Stats>("/stats"),
    load<Category[]>("/categories"),
    load<Page<JobCard>>("/jobs?sort=newest&page_size=6"),
    load<Page<JobCard>>("/jobs?workplace=remote&sort=newest&page_size=4"),
    load<Page<CompanyCard>>("/companies?page_size=8"),
  ]);
  const failed = <Alert>{t("loadFailed")}</Alert>;
  const steps = [
    { icon: Globe2, title: t("how1Title"), body: t("how1Body") },
    { icon: Copy, title: t("how2Title"), body: t("how2Body") },
    { icon: BadgeCheck, title: t("how3Title"), body: t("how3Body") },
    { icon: MousePointerClick, title: t("how4Title"), body: t("how4Body") },
  ];

  return (
    <>
      <Hero stats={stats} categories={categories ?? []} />

      <Container>
        <Section id="latest" className="mt-16">
          <SectionHeader id="latest" title={t("latestTitle")} href="/jobs" linkLabel={tn("viewAll")} />
          {!latest ? failed : latest.items.length ? <JobList jobs={latest.items} /> : (
            <EmptyState title={t("latestEmpty")} body={t("latestEmptyBody")} action={<Link href="/register" className={buttonClass("primary")}>{t("aiCta")}</Link>} />
          )}
        </Section>

        <Section id="categories">
          <SectionHeader id="categories" title={t("categoriesTitle")} href="/categories" linkLabel={tn("viewAll")} />
          {!categories ? failed : (
            <ul className="grid grid-cols-1 gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
              {categories.filter((c) => c.slug !== "other").slice(0, 12).map((c) => (
                <li key={c.slug} className="border-b border-line">
                  <Link href={`/jobs?category=${c.slug}`} className="flex items-baseline justify-between gap-3 py-3.5 hover:text-electric">
                    <span className="font-medium">{tc(c.slug)}</span>
                    <span className="tabular text-sm text-subtle">{t("categoryCount", { count: c.active_jobs })}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Section>

        <div className="mt-20 grid grid-cols-1 gap-16 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <Section id="remote" className="">
            <SectionHeader id="remote" title={t("remoteTitle")} href="/remote-jobs" linkLabel={tn("viewAll")} />
            {!remote ? failed : remote.items.length ? <JobList jobs={remote.items} /> : <EmptyState title={t("remoteEmpty")} />}
          </Section>
          <Section id="companies" className="">
            <SectionHeader id="companies" title={t("companiesTitle")} href="/companies" linkLabel={tn("viewAll")} />
            {!companies ? failed : companies.items.length ? (
              <ul className="divide-y divide-line">
                {companies.items.map((c) => (
                  <li key={c.slug}>
                    <Link href={`/companies/${c.slug}`} className="flex items-center gap-3 py-3 hover:text-electric">
                      <CompanyLogo name={c.name} url={c.logo_url} size="size-9" />
                      <span className="flex-1 truncate font-medium">{c.name}</span>
                      <span className="tabular text-sm text-subtle">{t("companyJobs", { count: c.active_jobs })}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title={t("companiesEmpty")} />}
          </Section>
        </div>

        <div className="mt-20">{stats ? <StatsBand stats={stats} /> : failed}</div>

        <Section id="how">
          <SectionHeader id="how" title={t("howTitle")} />
          <ol className="grid grid-cols-1 gap-8 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((step, i) => (
              <li key={step.title}>
                <div className="flex items-center gap-3">
                  <span className="tabular grid size-8 place-items-center rounded-full bg-navy text-sm font-semibold text-white">{i + 1}</span>
                  <step.icon className="size-5 text-electric" aria-hidden />
                </div>
                <h3 className="mt-4 font-semibold">{step.title}</h3>
                <p className="mt-1.5 text-[15px] leading-6 text-muted">{step.body}</p>
              </li>
            ))}
          </ol>
        </Section>

        <Section id="ai">
          <div className="grid grid-cols-1 gap-8 rounded-[var(--radius-panel)] bg-navy px-6 py-10 text-white sm:px-10 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] md:items-center">
            <div>
              <h2 id="ai" className="text-2xl font-semibold tracking-[-0.02em] sm:text-[1.75rem]">{t("aiTitle")}</h2>
              <p className="mt-3 max-w-xl leading-7 text-white/75">{t("aiBody")}</p>
            </div>
            <div className="md:justify-self-end">
              <Link href="/register" className={buttonClass("inverse", "lg")}>{t("aiCta")}</Link>
            </div>
          </div>
        </Section>

        <Section id="resources">
          <SectionHeader id="resources" title={t("resourcesTitle")} href="/career-resources" linkLabel={t("resourcesAll")} />
          <ul className="grid grid-cols-1 gap-x-8 gap-y-6 md:grid-cols-3">
            {articles.map((a) => (
              <li key={a.slug} className="border-t-2 border-navy pt-4">
                <Link href={`/career-resources/${a.slug}`} className="group block" lang="en">
                  <h3 className="font-semibold group-hover:text-electric">{a.title}</h3>
                  <p className="mt-1.5 text-[15px] leading-6 text-muted">{a.summary}</p>
                </Link>
              </li>
            ))}
          </ul>
        </Section>

        <div className="mt-20"><Newsletter /></div>
      </Container>
    </>
  );
}
