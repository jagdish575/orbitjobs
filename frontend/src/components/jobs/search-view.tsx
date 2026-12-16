import { getTranslations } from "next-intl/server";
import { buttonClass } from "@/components/ui/button";
import { Alert, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { filtersToQuery, parseFilters, type Filters } from "@/lib/filters";
import { getMe, query, serverApi, ServerApiError } from "@/lib/server-api";
import { alertQueryFrom } from "@/lib/candidate";
import { AlertForm } from "@/components/candidate/alert-form";
import { MatchedJobList } from "@/components/candidate/matched-job-list";
import type { Category, JobCard, Page } from "@/lib/types";
import { FiltersForm } from "./filters-form";
import { JobList } from "./job-row";

type Raw = Record<string, string | string[] | undefined>;

export async function SearchView({ raw, action, title, intro, fixed = {} }: { raw: Raw; action: string; title: string; intro?: string; fixed?: Filters }) {
  const t = await getTranslations("jobs");
  const te = await getTranslations("errors");
  const filters = parseFilters(raw);
  const effective = { ...filters, ...fixed };
  const dropped = Object.keys(raw).filter((k) => raw[k] && !(k in filters) && k !== "page").length > 0;

  let page: Page<JobCard> | null = null;
  let failed = false;
  try {
    page = await serverApi<Page<JobCard>>(`/jobs${query({ ...effective, page_size: 20 })}`);
  } catch (error) {
    failed = !(error instanceof ServerApiError && error.status === 422);
  }
  const categories = await serverApi<Category[]>("/categories").catch(() => [] as Category[]);
  const me = await getMe();
  const isCandidate = Boolean(me?.roles.includes("candidate") && me.email_verified);
  const ta = await getTranslations("candidateArea");
  const pages = page ? Math.max(1, Math.ceil(page.total / page.page_size)) : 1;
  const current = page?.page ?? 1;
  const pageHref = (n: number) => `${action}?${filtersToQuery({ ...filters, page: String(n) })}`;

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{title}</h1>
      {intro && <p className="mt-2 max-w-2xl text-muted">{intro}</p>}
      <div className="mt-8 grid gap-10 lg:grid-cols-[17rem_1fr]">
        <aside className="lg:sticky lg:top-24 lg:self-start">
          <details className="group lg:open" open>
            <summary className="mb-4 cursor-pointer list-none text-sm font-semibold lg:hidden">{t("filters")}</summary>
            <FiltersForm filters={filters} categories={categories} action={action} fixedWorkplace={fixed.workplace} />
          </details>
        </aside>
        <section aria-live="polite">
          {dropped && <div className="mb-4"><Alert tone="info">{t("invalid")}</Alert></div>}
          {isCandidate && (
            <details className="mb-6 rounded-[var(--radius-panel)] p-4 ring-1 ring-line">
              <summary className="cursor-pointer text-sm font-medium">{ta("createFromSearch")}</summary>
              <div className="mt-4"><AlertForm query={alertQueryFrom({ ...raw, ...fixed })} /></div>
            </details>
          )}
          {failed ? (
            <Alert>{te("generic")}</Alert>
          ) : !page || page.total === 0 ? (
            <EmptyState title={t("emptyTitle")} body={t("emptyBody")} />
          ) : (
            <>
              <p className="tabular text-sm text-muted">{t("results", { count: page.total })}</p>
              {isCandidate ? <MatchedJobList jobs={page.items} /> : <JobList jobs={page.items} />}
              {pages > 1 && (
                <nav className="mt-6 flex items-center justify-between border-t border-line pt-5" aria-label={t("page", { page: current, pages })}>
                  {current > 1 ? <Link href={pageHref(current - 1)} className={buttonClass("secondary", "sm")} rel="prev">{t("prev")}</Link> : <span />}
                  <span className="tabular text-sm text-muted">{t("page", { page: current, pages })}</span>
                  {current < pages ? <Link href={pageHref(current + 1)} className={buttonClass("secondary", "sm")} rel="next">{t("next")}</Link> : <span />}
                </nav>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
