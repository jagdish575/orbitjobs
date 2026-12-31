import type { ReactNode } from "react";
import { Badge } from "@/components/ui/misc";
import { bytes, fmtTime, type SystemStatus } from "@/lib/admin";

const LABEL: Record<string, [string, "success" | "warning" | "danger" | "neutral"]> = {
  ok: ["OK", "success"],
  up: ["Up", "success"],
  down: ["Down", "danger"],
  stale: ["Stale", "warning"],
  missing: ["Not running", "danger"],
  unknown: ["Unknown", "warning"],
  off: ["Off", "neutral"],
};

function State({ value }: { value: string }) {
  const [text, tone] = LABEL[value] ?? [value, "neutral"];
  return <Badge tone={tone}>{text}</Badge>;
}

function Card({ title, state, children }: { title: string; state?: string; children?: ReactNode }) {
  return (
    <section aria-label={title} className="rounded-[var(--radius-panel)] p-4 ring-1 ring-line">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">{title}</h2>
        {state && <State value={state} />}
      </div>
      <div className="space-y-1 text-sm text-muted">{children}</div>
    </section>
  );
}

/** Each part reports its own state; one part being down never hides the others. */
export function SystemCards({ status: s }: { status: SystemStatus }) {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card title="Database" state={s.database.status}>
          {s.database.size_bytes !== undefined && <p>Size {bytes(s.database.size_bytes)}</p>}
          {s.database.tables && <p>{Object.entries(s.database.tables).map(([k, v]) => `${k.replace(/_/g, " ")} ${v.toLocaleString("en-GB")}`).join(" · ")}</p>}
        </Card>
        <Card title="Redis" state={s.redis.status}>
          {s.redis.used_memory_bytes !== undefined && <p>Memory {bytes(s.redis.used_memory_bytes)}</p>}
        </Card>
        <Card title="Background worker" state={s.worker.status}>
          <p>{s.worker.last_seen_s === null ? "No heartbeat" : `Last heartbeat ${s.worker.last_seen_s} s ago`}</p>
          <p>Task queue {s.queues.celery ?? "—"} · emails waiting {s.queues.emails_queued}</p>
        </Card>
        <Card title="Virus scanner" state={s.clamav.status}>
          {s.clamav.status === "off" && <p>{s.clamav.scan_required ? "Not configured, and scanning is required: resume uploads are refused." : "Not configured (allowed in development)."}</p>}
          {s.clamav.status === "down" && <p>Resume uploads are refused until it answers.</p>}
        </Card>
        <Card title="Email sending" state={s.smtp.configured ? "ok" : "off"}>
          <p>{s.smtp.host}:{s.smtp.port}{s.smtp.tls ? " · TLS" : ""}{s.smtp.uses_login ? " · with login" : ""}</p>
        </Card>
        <Card title="Storage">
          <p>Media {s.storage.media_bytes === null ? "No folder" : bytes(s.storage.media_bytes)}</p>
          <p>Resumes {s.storage.resume_bytes === null ? "No folder" : bytes(s.storage.resume_bytes)}</p>
        </Card>
      </div>
      <section aria-label="Recent errors" className="rounded-[var(--radius-panel)] p-4 ring-1 ring-line">
        <h2 className="mb-3 text-sm font-semibold">Recent errors (7 days)</h2>
        {s.recent_errors.agent.length === 0 && s.recent_errors.email.length === 0 ? (
          <p className="text-sm text-muted">None.</p>
        ) : (
          <ul className="divide-y divide-line text-sm">
            {s.recent_errors.agent.map((e, i) => <li key={`a${i}`} className="py-1.5"><span className="text-muted">{fmtTime(e.created_at)} · agent · </span>{e.message}</li>)}
            {s.recent_errors.email.map((e, i) => <li key={`e${i}`} className="py-1.5"><span className="text-muted">{fmtTime(e.created_at)} · {e.kind.replace(/_/g, " ")} · </span>{e.last_error ?? "failed"}</li>)}
          </ul>
        )}
      </section>
    </div>
  );
}
