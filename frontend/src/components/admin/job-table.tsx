import { Badge } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { type AdminJobDetail, type AdminJobRow, fmtTime, words } from "@/lib/admin";

const TONE: Record<string, "neutral" | "blue" | "success" | "warning" | "danger"> = {
  active: "success",
  verified: "success",
  needs_review: "warning",
  draft: "warning",
  pending_verification: "blue",
  rejected: "danger",
  deleted: "danger",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={TONE[status] ?? "neutral"}>{words(status)}</Badge>;
}

export function JobTable({ items }: { items: AdminJobRow[] }) {
  return (
    <div className="overflow-x-auto rounded-[var(--radius-panel)] ring-1 ring-line">
      <table className="w-full min-w-[760px] text-sm">
        <thead className="bg-mist text-xs text-muted">
          <tr>{["Job", "Company", "Status", "Origin", "Found", "Published"].map((h) => <th key={h} className="px-3 py-2.5 text-start font-medium">{h}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((j) => (
            <tr key={j.id}>
              <td className="px-3 py-2"><Link href={`/admin/jobs/${j.id}`} className="font-medium text-electric hover:underline">{j.title}</Link></td>
              <td className="px-3 py-2">{j.company.name}</td>
              <td className="px-3 py-2">
                <StatusBadge status={j.status} />
                {j.review_reason && <span className="ms-2 text-xs text-muted">{words(j.review_reason)}</span>}
              </td>
              <td className="px-3 py-2 text-muted">{j.origin}</td>
              <td className="tabular px-3 py-2 text-muted">{fmtTime(j.first_discovered_at)}</td>
              <td className="tabular px-3 py-2 text-muted">{j.published_at ? fmtTime(j.published_at) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Rows({ head, rows, empty }: { head: string[]; rows: (string | number | null)[][]; empty: string }) {
  if (rows.length === 0) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <table className="w-full text-sm">
      <thead className="text-xs text-muted"><tr>{head.map((h) => <th key={h} className="py-1.5 pe-3 text-start font-medium">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-line">
        {rows.map((r, i) => <tr key={i}>{r.map((c, k) => <td key={k} className="py-1.5 pe-3 align-top">{c ?? "—"}</td>)}</tr>)}
      </tbody>
    </table>
  );
}

/** Where a job came from and what the pipeline and the link checks did with it. */
export function JobHistory({ detail }: { detail: AdminJobDetail }) {
  const rec = detail.source_record;
  return (
    <div className="space-y-6">
      <section>
        <h2 className="mb-2 text-sm font-semibold">Source record</h2>
        {rec ? (
          <p className="text-sm text-muted">External id {rec.external_id} · {words(rec.status)}{rec.reject_reason ? ` (${words(rec.reject_reason)})` : ""} · fetched {fmtTime(rec.fetched_at)}</p>
        ) : <p className="text-sm text-muted">Not from a discovery source.</p>}
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Processing</h2>
        <Rows head={["When", "Step", "Result", "Message"]} empty="No processing logs." rows={detail.processing_logs.map((l) => [fmtTime(l.created_at), l.step, l.status, l.message])} />
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Apply link checks</h2>
        <Rows head={["When", "Outcome", "HTTP", "Detail"]} empty="Not checked yet." rows={detail.verification_logs.map((l) => [fmtTime(l.checked_at), l.outcome, l.http_status, l.detail])} />
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Duplicates</h2>
        <Rows head={["When", "Layer", "Score", "Record"]} empty="No duplicates recorded." rows={detail.duplicates.map((d) => [fmtTime(d.created_at), d.layer, d.score.toFixed(2), d.record_id])} />
      </section>
    </div>
  );
}
