import { CompanyAdminForm } from "@/components/admin/company-admin";
import { FilterForm, inputClass, Labelled, Pager, Table } from "@/components/admin/list-bits";
import { PageTitle, Panel } from "@/components/admin/ui";
import { Badge, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import type { AdminCompany } from "@/lib/admin";
import { query, serverApi } from "@/lib/server-api";

const STATUSES = ["unverified", "pending", "verified", "rejected"];
const TONE = { verified: "success", pending: "warning", rejected: "danger", unverified: "neutral" } as const;

export default async function AdminCompaniesPage({ searchParams }: { searchParams: Promise<{ q?: string; status?: string; page?: string }> }) {
  const sp = await searchParams;
  const page = Math.max(1, Number(sp.page) || 1);
  const filters = { q: sp.q, status: STATUSES.includes(sp.status ?? "") ? sp.status : undefined };
  const data = await serverApi<{ items: AdminCompany[]; total: number; page_size: number }>(`/admin/companies${query({ ...filters, page })}`);
  return (
    <>
      <PageTitle sub={`${data.total.toLocaleString("en-GB")} companies`}>Companies</PageTitle>
      <FilterForm>
        <Labelled id="q" label="Search"><input id="q" name="q" defaultValue={sp.q} placeholder="Name or slug" className={inputClass} /></Labelled>
        <Labelled id="status" label="Verification">
          <select id="status" name="status" defaultValue={filters.status ?? ""} className={inputClass}><option value="">Any</option>{STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        </Labelled>
      </FilterForm>
      {data.items.length === 0 ? <EmptyState title="No companies match" /> : (
        <Table head={["Company", "Verification", "Open jobs", "Country", "Website"]}>
          {data.items.map((c) => (
            <tr key={c.id}>
              <td className="px-3 py-2"><Link href={`/admin/companies/${c.id}`} className="font-medium text-electric hover:underline">{c.name}</Link></td>
              <td className="px-3 py-2"><Badge tone={TONE[c.verification_status as keyof typeof TONE] ?? "neutral"}>{c.verification_status}</Badge></td>
              <td className="tabular px-3 py-2">{c.open_jobs}</td>
              <td className="px-3 py-2 text-muted">{c.country ?? "—"}</td>
              <td className="px-3 py-2 text-muted">{c.website ?? "—"}</td>
            </tr>
          ))}
        </Table>
      )}
      <Pager page={page} total={data.total} size={data.page_size} href={(p) => `/admin/companies${query({ ...filters, page: p })}`} />
      <div className="mt-8 max-w-2xl"><Panel title="Add a company"><CompanyAdminForm /></Panel></div>
    </>
  );
}
