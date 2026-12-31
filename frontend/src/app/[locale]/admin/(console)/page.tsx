import { PageTitle, Panel, Tiles } from "@/components/admin/ui";
import { Spark } from "@/components/admin/spark";
import { Link } from "@/i18n/navigation";
import type { Overview } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

const n = (v: number | undefined) => (v ?? 0).toLocaleString("en-GB");

export default async function AdminOverview() {
  const o = await serverApi<Overview>("/admin/overview");
  const roles = o.users.by_role;
  return (
    <>
      <PageTitle sub="Live figures. Page views and Apply clicks are counted by JobOrbit itself.">Overview</PageTitle>
      <div className="space-y-6">
        <Tiles items={[
          ["Waiting for review", <Link key="r" href="/admin/jobs?status=needs_review" className="hover:underline">{n(o.jobs.pending_review)}</Link>],
          ["Open jobs", n((o.jobs.by_status.active ?? 0) + (o.jobs.by_status.verified ?? 0))],
          ["Job page views", n(o.job_page_views_30d), "last 30 days"],
          ["Apply clicks", n(o.apply_clicks_30d), "last 30 days"],
          ["Candidates", n(roles.candidate)],
          ["Employers", n(roles.employer)],
          ["Companies pending", n(o.companies.pending), `${n(o.companies.verified)} verified`],
          ["Duplicates recorded", n(o.jobs.duplicates)],
        ]} />
        <div className="grid gap-6 md:grid-cols-2">
          <Panel title="Job page views, last 30 days">
            <Spark label="Job page views, last 30 days" values={o.series.map((s) => s.views)} />
          </Panel>
          <Panel title="Apply clicks, last 30 days">
            <Spark label="Apply clicks, last 30 days" values={o.series.map((s) => s.apply_clicks)} />
          </Panel>
        </div>
        <div className="grid gap-6 md:grid-cols-3">
          <Panel title="Email, last 7 days">
            <dl className="grid grid-cols-3 gap-2 text-sm">
              {(["sent", "failed", "suppressed"] as const).map((k) => (
                <div key={k}><dt className="text-muted">{k}</dt><dd className="tabular text-lg font-semibold">{n(o.email_7d[k])}</dd></div>
              ))}
            </dl>
          </Panel>
          <Panel title="Discovery today (UTC)">
            <dl className="grid grid-cols-3 gap-2 text-sm">
              {(["discovered", "published", "duplicates"] as const).map((k) => (
                <div key={k}><dt className="text-muted">{k}</dt><dd className="tabular text-lg font-semibold">{n(o.discovery_today[k])}</dd></div>
              ))}
            </dl>
          </Panel>
          <Panel title="Accounts">
            <dl className="grid grid-cols-3 gap-2 text-sm">
              {(["active", "suspended", "deleted"] as const).map((k) => (
                <div key={k}><dt className="text-muted">{k}</dt><dd className="tabular text-lg font-semibold">{n(o.users.by_status[k])}</dd></div>
              ))}
            </dl>
          </Panel>
        </div>
      </div>
    </>
  );
}
