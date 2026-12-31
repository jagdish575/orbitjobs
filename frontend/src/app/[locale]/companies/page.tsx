import { BadgeCheck, Search } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { CompanyLogo } from "@/components/jobs/job-row";
import { buttonClass } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { Container, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { countryName } from "@/lib/format";
import { query, serverApi } from "@/lib/server-api";
import type { CompanyCard, Page } from "@/lib/types";

export async function generateMetadata() {
  return { title: (await getTranslations("companies"))("title") };
}

export default async function CompaniesPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ q?: string; page?: string }> }) {
  setRequestLocale((await params).locale);
  const { q, page } = await searchParams;
  const t = await getTranslations("companies");
  const tj = await getTranslations("jobs");
  const locale = await getLocale();
  const pageNum = /^\d{1,3}$/.test(page ?? "") ? Number(page) : 1;
  const data = await serverApi<Page<CompanyCard>>(`/companies${query({ q: q?.slice(0, 200), page: pageNum, page_size: 24 })}`).catch(() => null);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <Container className="py-10">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{t("title")}</h1>
      <p className="mt-2 text-muted">{t("intro")}</p>
      <form action={`/${locale}/companies`} method="get" role="search" className="mt-6 flex max-w-lg gap-2">
        <label className="relative flex-1">
          <span className="sr-only">{t("search")}</span>
          <Search className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-subtle" aria-hidden />
          <Input name="q" defaultValue={q} placeholder={t("search")} className="ps-9" maxLength={200} />
        </label>
        <button className={buttonClass("primary")} type="submit">{tj("apply")}</button>
      </form>
      <div className="mt-8">
        {!data || data.items.length === 0 ? <EmptyState title={t("empty")} /> : (
          <ul className="grid grid-cols-1 gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((c) => (
              <li key={c.slug} className="border-b border-line">
                <Link href={`/companies/${c.slug}`} className="flex items-center gap-3 py-4 hover:text-electric">
                  <CompanyLogo name={c.name} url={c.logo_url} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5 font-medium">
                      <span className="truncate">{c.name}</span>
                      {c.verification_status === "verified" && <BadgeCheck className="size-4 shrink-0 text-electric" aria-label={t("verified")} />}
                    </span>
                    <span className="block truncate text-sm text-subtle">{[c.industry, countryName(c.country, locale)].filter(Boolean).join(", ")}</span>
                  </span>
                  <span className="tabular shrink-0 text-sm text-muted">{t("openRoles", { count: c.active_jobs })}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {pages > 1 && (
          <nav className="mt-6 flex justify-between">
            {pageNum > 1 ? <Link href={`/companies?${new URLSearchParams({ ...(q ? { q } : {}), page: String(pageNum - 1) })}`} className={buttonClass("secondary", "sm")}>{tj("prev")}</Link> : <span />}
            {pageNum < pages ? <Link href={`/companies?${new URLSearchParams({ ...(q ? { q } : {}), page: String(pageNum + 1) })}`} className={buttonClass("secondary", "sm")}>{tj("next")}</Link> : <span />}
          </nav>
        )}
      </div>
    </Container>
  );
}
