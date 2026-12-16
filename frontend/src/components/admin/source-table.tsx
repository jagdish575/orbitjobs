"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { fmtTime, type Source } from "@/lib/admin";
import { apiFetch } from "@/lib/api";

function failure(err: unknown): string {
  return err instanceof Error && err.message ? err.message : "The request failed. Try again.";
}

export function SourceToggle({ id, enabled, name }: { id: string; enabled: boolean; name: string }) {
  const router = useRouter();
  const [on, setOn] = useState(enabled);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button" role="switch" aria-checked={on} aria-label={`Enable ${name}`} disabled={busy}
        onClick={async () => {
          setBusy(true);
          setError(null);
          try {
            await apiFetch(`/admin/sources/${id}`, { method: "PATCH", json: { enabled: !on } });
            setOn(!on);
            router.refresh();
          } catch (err) {
            setError(failure(err));
          } finally {
            setBusy(false);
          }
        }}
        className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${on ? "bg-electric" : "bg-line"} disabled:opacity-60`}
      >
        <span className={`absolute top-0.5 size-5 rounded-full bg-white shadow transition-[inset-inline-start] ${on ? "start-[1.375rem]" : "start-0.5"}`} />
      </button>
      {error && <span role="alert" className="max-w-48 text-xs text-danger">{error}</span>}
    </span>
  );
}

export function SourceRun({ id }: { id: string }) {
  const [state, setState] = useState<"idle" | "busy" | "queued">("idle");
  const [error, setError] = useState<string | null>(null);
  return (
    <span className="inline-flex items-center gap-2">
      <Button type="button" variant="ghost" size="sm" loading={state === "busy"} disabled={state === "queued"}
        onClick={async () => {
          setState("busy");
          setError(null);
          try {
            await apiFetch(`/admin/sources/${id}/run`, { method: "POST" });
            setState("queued");
          } catch (err) {
            setError(failure(err));
            setState("idle");
          }
        }}>
        {state === "queued" ? "Queued" : "Run"}
      </Button>
      {error && <span role="alert" className="max-w-48 text-xs text-danger">{error}</span>}
    </span>
  );
}

export function SourceTable({ sources }: { sources: Source[] }) {
  return (
    <div className="overflow-x-auto rounded-[var(--radius-panel)] ring-1 ring-line">
      <table className="w-full min-w-[760px] text-sm">
        <thead className="bg-mist text-start text-xs text-muted">
          <tr>
            {["On", "Company", "Source", "Priority", "Last check", "Status", "Jobs seen", ""].map((h) => <th key={h} className="px-3 py-2.5 text-start font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {sources.map((s) => (
            <tr key={s.id}>
              <td className="px-3 py-2"><SourceToggle id={s.id} enabled={s.enabled} name={s.company_name} /></td>
              <td className="px-3 py-2 font-medium">{s.company_name}{s.attribution_required && <span className="ms-2"><Badge tone="warning">needs attribution</Badge></span>}</td>
              <td className="px-3 py-2 text-muted">{s.kind}:{s.identifier}{s.terms_url && <a href={s.terms_url} target="_blank" rel="noreferrer" className="ms-2 text-electric hover:underline">terms</a>}</td>
              <td className="tabular px-3 py-2">{s.priority}</td>
              <td className="px-3 py-2 text-muted">{fmtTime(s.last_checked_at)}</td>
              <td className="px-3 py-2">{s.last_status ? <Badge tone={s.last_status === "ok" ? "success" : "danger"}>{s.last_status}</Badge> : <span className="text-subtle">never</span>}
                {s.last_error && <span className="ms-2 text-xs text-danger" title={s.last_error}>{s.last_error.slice(0, 40)}</span>}</td>
              <td className="tabular px-3 py-2">{s.jobs_seen_last}</td>
              <td className="px-3 py-2"><SourceRun id={s.id} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
