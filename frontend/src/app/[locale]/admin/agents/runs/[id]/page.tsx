import { notFound } from "next/navigation";
import { PageTitle, Panel, Tiles } from "@/components/admin/ui";
import { duration, fmtTime, type Run } from "@/lib/admin";
import { serverApiOrNull } from "@/lib/server-api";

type Detail = { run: Run; logs: { level: string; message: string; context: Record<string, unknown>; created_at: string }[]; processing: { step: string; status: string; message: string | null; record_id: string | null; created_at: string }[] };

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/.test(id)) notFound();
  const data = await serverApiOrNull<Detail>(`/admin/runs/${id}`);
  if (!data) notFound();
  const { run } = data;
  return (
    <>
      <PageTitle sub={`${run.trigger} · ${fmtTime(run.started_at)} · ${duration(run.started_at, run.finished_at)}`}>Run {run.status}</PageTitle>
      <div className="space-y-6">
        <Tiles items={Object.entries(run.counts).slice(0, 12).map(([k, v]) => [k.replaceAll("_", " "), v] as [string, number])} />
        {run.error && <Panel title="Error"><pre className="whitespace-pre-wrap text-xs text-danger">{run.error}</pre></Panel>}
        <Panel title="Agent log">
          {data.logs.length === 0 ? <p className="text-sm text-muted">No log entries.</p> : (
            <ul className="space-y-1.5 font-mono text-xs">{data.logs.map((l, i) => <li key={i}><span className={l.level === "error" ? "text-danger" : "text-subtle"}>{l.level}</span> {l.message} <span className="text-subtle">{JSON.stringify(l.context)}</span></li>)}</ul>
          )}
        </Panel>
        <Panel title="Processing issues">
          {data.processing.length === 0 ? <p className="text-sm text-muted">None.</p> : (
            <ul className="space-y-1.5 text-xs">{data.processing.map((p, i) => <li key={i}><b>{p.step}</b> {p.status}: {p.message}</li>)}</ul>
          )}
        </Panel>
      </div>
    </>
  );
}
