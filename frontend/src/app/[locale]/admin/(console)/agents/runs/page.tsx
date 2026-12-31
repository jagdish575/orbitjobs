import { PageTitle } from "@/components/admin/ui";
import { Badge, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { duration, fmtTime, type Run } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

export default async function RunsPage({ searchParams }: { searchParams: Promise<{ page?: string }> }) {
  const page = Math.max(1, Number((await searchParams).page) || 1);
  const data = await serverApi<{ items: Run[]; total: number; page_size: number }>(`/admin/runs?page=${page}`);
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  return (
    <>
      <PageTitle sub={`${data.total} runs`}>Runs</PageTitle>
      {data.items.length === 0 ? <EmptyState title="No runs yet" body="Enable some sources, then run discovery from the agent page." /> : (
        <div className="overflow-x-auto rounded-[var(--radius-panel)] ring-1 ring-line">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-mist text-xs text-muted"><tr>{["Started", "Trigger", "Status", "Duration", "Sources", "New", "Published", "Duplicates", "Rejected"].map((h) => <th key={h} className="px-3 py-2.5 text-start font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-line">
              {data.items.map((r) => (
                <tr key={r.id}>
                  <td className="px-3 py-2"><Link href={`/admin/agents/runs/${r.id}`} className="text-electric hover:underline">{fmtTime(r.started_at)}</Link></td>
                  <td className="px-3 py-2">{r.trigger}</td>
                  <td className="px-3 py-2"><Badge tone={r.status === "completed" ? "success" : r.status === "running" ? "blue" : "warning"}>{r.status}</Badge></td>
                  <td className="tabular px-3 py-2">{duration(r.started_at, r.finished_at)}</td>
                  <td className="tabular px-3 py-2">{r.counts.sources_checked ?? 0}{r.counts.sources_failed ? <span className="text-danger"> ({r.counts.sources_failed} failed)</span> : null}</td>
                  <td className="tabular px-3 py-2">{r.counts.new ?? 0}</td>
                  <td className="tabular px-3 py-2">{r.counts.published ?? 0}</td>
                  <td className="tabular px-3 py-2">{r.counts.duplicates ?? 0}</td>
                  <td className="tabular px-3 py-2">{r.counts.rejected ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {pages > 1 && <nav className="mt-4 flex justify-between text-sm">{page > 1 ? <Link href={`/admin/agents/runs?page=${page - 1}`}>Previous</Link> : <span />}{page < pages ? <Link href={`/admin/agents/runs?page=${page + 1}`}>Next</Link> : <span />}</nav>}
    </>
  );
}
