import { notFound } from "next/navigation";
import { CompanyAdminForm } from "@/components/admin/company-admin";
import { StatusBadge } from "@/components/admin/job-table";
import { Table } from "@/components/admin/list-bits";
import { PageTitle, Panel } from "@/components/admin/ui";
import { Link } from "@/i18n/navigation";
import { type AdminCompanyDetail, fmtTime } from "@/lib/admin";
import { serverApiOrNull } from "@/lib/server-api";

export default async function AdminCompanyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) notFound();
  const detail = await serverApiOrNull<AdminCompanyDetail>(`/admin/companies/${id}`);
  if (!detail) notFound();
  const c = detail.company;
  return (
    <>
      <p className="mb-2 text-sm"><Link href="/admin/companies" className="text-electric hover:underline">All companies</Link></p>
      <PageTitle sub={`${c.verification_status} · ${c.open_jobs} open jobs`}>{c.name}</PageTitle>
      <div className="grid gap-6 lg:grid-cols-[1fr_24rem]">
        <div className="space-y-6">
          <Panel title="Vacancies">
            {detail.vacancies.length === 0 ? <p className="text-sm text-muted">No jobs.</p> : (
              <Table head={["Job", "Status", "Origin", "Published"]} minWidth={560}>
                {detail.vacancies.map((j) => (
                  <tr key={j.id}>
                    <td className="px-3 py-2"><Link href={`/admin/jobs/${j.id}`} className="text-electric hover:underline">{j.title}</Link></td>
                    <td className="px-3 py-2"><StatusBadge status={j.status} /></td>
                    <td className="px-3 py-2 text-muted">{j.origin}</td>
                    <td className="tabular px-3 py-2 text-muted">{j.published_at ? fmtTime(j.published_at) : "—"}</td>
                  </tr>
                ))}
              </Table>
            )}
          </Panel>
          <Panel title="Hiring team">
            {detail.team.length === 0 ? <p className="text-sm text-muted">No employer accounts. This company comes from discovery.</p> : (
              <ul className="divide-y divide-line text-sm">
                {detail.team.map((m) => <li key={m.user_id} className="py-1.5"><Link href={`/admin/users/${m.user_id}`} className="text-electric hover:underline">{m.name}</Link> <span className="text-muted">{m.email}{m.is_owner ? " · owner" : ""}</span></li>)}
              </ul>
            )}
          </Panel>
          <Panel title="Discovery sources">
            {detail.sources.length === 0 ? <p className="text-sm text-muted">None.</p> : (
              <ul className="text-sm">{detail.sources.map((s) => <li key={s.id}>{s.kind} · {s.identifier}{s.enabled ? "" : " (disabled)"}</li>)}</ul>
            )}
          </Panel>
        </div>
        <Panel title="Edit"><CompanyAdminForm company={c} /></Panel>
      </div>
    </>
  );
}
