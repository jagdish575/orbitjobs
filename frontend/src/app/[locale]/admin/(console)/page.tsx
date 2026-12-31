import { PageTitle, Panel, Tiles } from "@/components/admin/ui";
import { Badge } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { type AgentConfig, type AgentHealth, type DailyReport, fmtTime } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

export default async function AdminOverview() {
  const [{ config, health }, report] = await Promise.all([
    serverApi<{ config: AgentConfig; health: AgentHealth }>("/admin/agent"),
    serverApi<DailyReport>("/admin/reports/daily"),
  ]);
  const beat = health.worker_heartbeat_age_s;
  const workerOk = beat !== null && beat < 180;

  return (
    <>
      <PageTitle sub={`Today (UTC): ${report.day}`}>Overview</PageTitle>
      <div className="space-y-6">
        <Tiles items={[
          ["Published today", `${report.published} / ${report.target}`],
          ["Discovered today", report.discovered],
          ["Duplicates today", report.duplicates],
          ["Awaiting verification", report.awaiting_verification],
          ["Rejected today", report.rejected],
          ["Sources ok / failed", `${report.sources_ok} / ${report.sources_failed}`],
          ["AI tokens today", report.ai_tokens, `$${report.ai_cost_usd.toFixed(4)} est.`],
          ["AI failures today", report.ai_failures],
        ]} />
        <div className="grid gap-6 md:grid-cols-2">
          <Panel title="Engine">
            <ul className="space-y-2 text-sm">
              <li>State: <Badge tone={config.state === "running" ? "success" : "warning"}>{config.state}</Badge></li>
              <li>Worker: {workerOk ? <Badge tone="success">alive ({beat}s ago)</Badge> : <Badge tone="danger">{beat === null ? "no heartbeat" : `silent ${beat}s`}</Badge>}</li>
              <li>Queue length: {health.queue_length ?? "unknown"}</li>
              <li>Last run: {health.last_run ? <>{health.last_run.status} · {fmtTime(health.last_run.started_at)}</> : "never"}</li>
              <li>Duplicate rate (7 days): {(health.duplicate_rate_7d * 100).toFixed(1)}%</li>
              <li>Verification failures (24 h): {health.verification_failures_24h}</li>
            </ul>
            <Link href="/admin/agents" className="mt-4 inline-block text-sm font-medium text-electric hover:underline">Open agent controls</Link>
          </Panel>
          <Panel title="Records by status">
            <ul className="grid grid-cols-2 gap-2 text-sm">
              {Object.entries(health.records).map(([k, v]) => <li key={k} className="flex justify-between"><span className="text-muted">{k}</span><span className="tabular">{v}</span></li>)}
            </ul>
          </Panel>
        </div>
        <Panel title="Today by source">
          {report.by_source.length === 0 ? <p className="text-sm text-muted">No records fetched today.</p> : (
            <table className="w-full text-sm">
              <thead className="text-xs text-muted"><tr><th className="py-1 text-start">Source</th><th className="text-end">New records</th><th className="text-end">Published</th></tr></thead>
              <tbody>{report.by_source.map((s) => <tr key={s.source_id} className="border-t border-line"><td className="py-1.5">{s.company} <span className="text-subtle">{s.source}</span></td><td className="tabular text-end">{s.new_records}</td><td className="tabular text-end">{s.published}</td></tr>)}</tbody>
            </table>
          )}
        </Panel>
      </div>
    </>
  );
}
