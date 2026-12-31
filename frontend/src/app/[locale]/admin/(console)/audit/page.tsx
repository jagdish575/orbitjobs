import { AuditRows, FilterForm, inputClass, Labelled, Pager } from "@/components/admin/list-bits";
import { PageTitle } from "@/components/admin/ui";
import { EmptyState } from "@/components/ui/misc";
import type { AuditEntry } from "@/lib/admin";
import { query, serverApi } from "@/lib/server-api";

type Search = { actor?: string; action?: string; target_type?: string; target_id?: string; from?: string; to?: string; page?: string };

export default async function AdminAuditPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const page = Math.max(1, Number(sp.page) || 1);
  const filters = { actor: sp.actor, action: sp.action, target_type: sp.target_type, target_id: sp.target_id, from: sp.from, to: sp.to };
  const data = await serverApi<{ items: AuditEntry[]; total: number; page_size: number }>(`/admin/audit${query({ ...filters, page })}`);
  return (
    <>
      <PageTitle sub={`${data.total.toLocaleString("en-GB")} entries`}>Audit log</PageTitle>
      <FilterForm>
        <Labelled id="actor" label="By (email or id)"><input id="actor" name="actor" defaultValue={sp.actor} className={inputClass} /></Labelled>
        <Labelled id="action" label="Action"><input id="action" name="action" defaultValue={sp.action} placeholder="e.g. user or job.delete" className={inputClass} /></Labelled>
        <Labelled id="target_id" label="Target id"><input id="target_id" name="target_id" defaultValue={sp.target_id} className={inputClass} /></Labelled>
        <Labelled id="from" label="From"><input id="from" name="from" type="date" defaultValue={sp.from} className={inputClass} /></Labelled>
        <Labelled id="to" label="To"><input id="to" name="to" type="date" defaultValue={sp.to} className={inputClass} /></Labelled>
      </FilterForm>
      {data.items.length === 0 ? <EmptyState title="No entries match" /> : <AuditRows items={data.items} />}
      <Pager page={page} total={data.total} size={data.page_size} href={(p) => `/admin/audit${query({ ...filters, page: p })}`} />
    </>
  );
}
