import { JobTable } from "@/components/admin/job-table";
import { PageTitle } from "@/components/admin/ui";
import { buttonClass } from "@/components/ui/button";
import { controlClass } from "@/components/ui/field";
import { EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { type AdminJobRow, JOB_STATUSES, words } from "@/lib/admin";
import { query, serverApi } from "@/lib/server-api";

type Search = { q?: string; status?: string; origin?: string; company?: string; from?: string; to?: string; page?: string };

export default async function AdminJobsPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const page = Math.max(1, Number(sp.page) || 1);
  const status = JOB_STATUSES.includes(sp.status as (typeof JOB_STATUSES)[number]) ? sp.status : undefined;
  const origin = sp.origin === "employer" || sp.origin === "discovery" ? sp.origin : undefined;
  const filters = { q: sp.q, status, origin, company: sp.company, from: sp.from, to: sp.to };
  const data = await serverApi<{ items: AdminJobRow[]; total: number; page_size: number }>(`/admin/jobs${query({ ...filters, page })}`);
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const link = (p: number) => `/admin/jobs${query({ ...filters, page: p })}`;
  return (
    <>
      <PageTitle sub={`${data.total.toLocaleString("en-GB")} jobs`}>Jobs</PageTitle>
      <form method="get" className="mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_11rem_9rem_9rem_9rem_auto]">
        <label className="sr-only" htmlFor="q">Search</label>
        <input id="q" name="q" defaultValue={sp.q} placeholder="Title, company or slug" className={`${controlClass} h-10`} />
        <label className="sr-only" htmlFor="status">Status</label>
        <select id="status" name="status" defaultValue={status ?? ""} className={`${controlClass} h-10`}>
          <option value="">Any status</option>
          {JOB_STATUSES.map((s) => <option key={s} value={s}>{words(s)}</option>)}
        </select>
        <label className="sr-only" htmlFor="origin">Origin</label>
        <select id="origin" name="origin" defaultValue={origin ?? ""} className={`${controlClass} h-10`}>
          <option value="">Any origin</option>
          <option value="discovery">Discovered</option>
          <option value="employer">Employer</option>
        </select>
        <label className="sr-only" htmlFor="from">Found from</label>
        <input id="from" name="from" type="date" defaultValue={sp.from} className={`${controlClass} h-10`} />
        <label className="sr-only" htmlFor="to">Found until</label>
        <input id="to" name="to" type="date" defaultValue={sp.to} className={`${controlClass} h-10`} />
        <button type="submit" className={buttonClass("secondary", "sm", "h-10")}>Filter</button>
      </form>
      {data.items.length === 0 ? <EmptyState title="No jobs match" body="Change the filters or clear the search." /> : <JobTable items={data.items} />}
      {pages > 1 && (
        <nav aria-label="Pages" className="mt-4 flex justify-between text-sm">
          {page > 1 ? <Link href={link(page - 1)}>Previous</Link> : <span />}
          <span className="text-muted">Page {page} of {pages}</span>
          {page < pages ? <Link href={link(page + 1)}>Next</Link> : <span />}
        </nav>
      )}
    </>
  );
}
