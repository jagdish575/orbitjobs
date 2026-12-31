import { FilterForm, inputClass, Labelled, Pager, Table } from "@/components/admin/list-bits";
import { PageTitle } from "@/components/admin/ui";
import { Badge, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { type AdminUser, fmtTime, words } from "@/lib/admin";
import { query, serverApi } from "@/lib/server-api";

const ROLES = ["candidate", "employer", "admin", "super_admin"];
const STATUSES = ["active", "suspended", "deleted"];

export default async function AdminUsersPage({ searchParams }: { searchParams: Promise<{ q?: string; role?: string; status?: string; page?: string }> }) {
  const sp = await searchParams;
  const page = Math.max(1, Number(sp.page) || 1);
  const filters = { q: sp.q, role: ROLES.includes(sp.role ?? "") ? sp.role : undefined, status: STATUSES.includes(sp.status ?? "") ? sp.status : undefined };
  const data = await serverApi<{ items: AdminUser[]; total: number; page_size: number }>(`/admin/users${query({ ...filters, page })}`);
  return (
    <>
      <PageTitle sub={`${data.total.toLocaleString("en-GB")} accounts`}>Users</PageTitle>
      <FilterForm>
        <Labelled id="q" label="Search"><input id="q" name="q" defaultValue={sp.q} placeholder="Name or email" className={inputClass} /></Labelled>
        <Labelled id="role" label="Role">
          <select id="role" name="role" defaultValue={filters.role ?? ""} className={inputClass}><option value="">Any role</option>{ROLES.map((r) => <option key={r} value={r}>{words(r)}</option>)}</select>
        </Labelled>
        <Labelled id="status" label="Status">
          <select id="status" name="status" defaultValue={filters.status ?? ""} className={inputClass}><option value="">Any status</option>{STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        </Labelled>
      </FilterForm>
      {data.items.length === 0 ? <EmptyState title="No accounts match" /> : (
        <Table head={["Name", "Email", "Roles", "Status", "Joined"]}>
          {data.items.map((u) => (
            <tr key={u.id}>
              <td className="px-3 py-2"><Link href={`/admin/users/${u.id}`} className="font-medium text-electric hover:underline">{u.full_name || "—"}</Link></td>
              <td className="px-3 py-2">{u.email}{!u.email_verified && <span className="ms-2 text-xs text-warning">unverified</span>}</td>
              <td className="px-3 py-2 text-muted">{u.roles.map(words).join(", ")}</td>
              <td className="px-3 py-2"><Badge tone={u.status === "active" ? "success" : u.status === "suspended" ? "warning" : "danger"}>{u.status}</Badge></td>
              <td className="tabular px-3 py-2 text-muted">{fmtTime(u.created_at)}</td>
            </tr>
          ))}
        </Table>
      )}
      <Pager page={page} total={data.total} size={data.page_size} href={(p) => `/admin/users${query({ ...filters, page: p })}`} />
    </>
  );
}
