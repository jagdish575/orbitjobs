import { JobActions, JobEditForm } from "@/components/admin/job-actions";
import { JobHistory, StatusBadge } from "@/components/admin/job-table";
import { PageTitle, Panel } from "@/components/admin/ui";
import { Link } from "@/i18n/navigation";
import { type AdminJobDetail, fmtTime, words } from "@/lib/admin";
import { serverApiOrNull } from "@/lib/server-api";
import { notFound } from "next/navigation";

export default async function AdminJobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) notFound();
  const detail = await serverApiOrNull<AdminJobDetail>(`/admin/jobs/${id}`);
  if (!detail) notFound();
  const job = detail.job;
  const facts: [string, string | null][] = [
    ["Company", job.company.name],
    ["Origin", job.origin],
    ["Location", [job.location_text, job.country].filter(Boolean).join(" · ") || null],
    ["Category", job.category],
    ["Skills", job.skills.join(", ") || null],
    ["Apply link", job.application_url],
    ["Found", fmtTime(job.first_discovered_at)],
    ["Published", job.published_at ? fmtTime(job.published_at) : null],
    ["Expires", job.expires_at ? fmtTime(job.expires_at) : null],
    ["Last link check", job.last_verified_at ? fmtTime(job.last_verified_at) : null],
    ["Status before deletion", job.status_before_delete ? words(job.status_before_delete) : null],
  ];
  return (
    <>
      <p className="mb-2 text-sm"><Link href="/admin/jobs" className="text-electric hover:underline">All jobs</Link></p>
      <PageTitle sub={<span className="inline-flex items-center gap-2"><StatusBadge status={job.status} />{job.review_reason && <span>{words(job.review_reason)}</span>}</span>}>{job.title}</PageTitle>
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-6">
          <Panel title="Details">
            <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[10rem_1fr]">
              {facts.map(([k, v]) => (
                <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="break-words">{v ?? "—"}</dd></div>
              ))}
            </dl>
            {["active", "verified", "expired", "closed"].includes(job.status) && (
              <p className="mt-4 text-sm"><Link href={`/jobs/${job.slug}`} className="text-electric hover:underline">Open the public job page</Link></p>
            )}
          </Panel>
          <Panel title="History"><JobHistory detail={detail} /></Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Moderation"><JobActions id={job.id} status={job.status} /></Panel>
          <Panel title="Edit"><JobEditForm id={job.id} job={job} /></Panel>
        </div>
      </div>
    </>
  );
}
