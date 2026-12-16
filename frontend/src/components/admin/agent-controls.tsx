"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";

const ACTIONS = [
  { action: "start", label: "Start", enabledIn: ["stopped"] },
  { action: "pause", label: "Pause", enabledIn: ["running"] },
  { action: "resume", label: "Resume", enabledIn: ["paused"] },
  { action: "stop", label: "Stop", enabledIn: ["running", "paused"] },
] as const;

const JOBS = [
  { path: "/admin/agent/run", label: "Run discovery now", json: {}, needsRunning: true },
  { path: "/admin/agent/retry-failed", label: "Retry failed records" },
  { path: "/admin/agent/dedup", label: "Re-check possible duplicates" },
  { path: "/admin/agent/verify", label: "Verify open jobs" },
] as const;

export function AgentControls({ state }: { state: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function call(key: string, path: string, json?: object) {
    setBusy(key);
    setMessage(null);
    try {
      await apiFetch(path, json === undefined ? { method: "POST" } : { method: "POST", json });
      setMessage(key.startsWith("/") ? "Queued. Refresh in a minute to see results." : null);
      router.refresh();
    } catch (err) {
      setMessage(err instanceof Error && err.message ? err.message : "That didn't work. Check the worker is running and try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {ACTIONS.map((a) => (
          <Button key={a.action} type="button" variant={a.action === "stop" ? "danger" : "secondary"} size="sm"
            disabled={!(a.enabledIn as readonly string[]).includes(state)} loading={busy === a.action}
            onClick={() => call(a.action, `/admin/agent/${a.action}`)}>
            {a.label}
          </Button>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        {JOBS.map((j) => (
          <Button key={j.path} type="button" variant="ghost" size="sm" loading={busy === j.path}
            disabled={"needsRunning" in j && state !== "running"}
            title={"needsRunning" in j && state !== "running" ? "Start or resume the agent first" : undefined}
            onClick={() => call(j.path, j.path, "json" in j ? j.json : undefined)}>
            {j.label}
          </Button>
        ))}
      </div>
      {message && <p role="status" className="text-sm text-muted">{message}</p>}
    </div>
  );
}
