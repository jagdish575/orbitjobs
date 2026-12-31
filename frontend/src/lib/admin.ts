export type AgentConfig = {
  state: "running" | "paused" | "stopped" | string;
  daily_target: number;
  discovery_interval_minutes: number;
  verify_interval_minutes: number;
  ai_daily_token_budget: number;
  updated_at: string;
};

export type AgentHealth = {
  state: string;
  last_run: { id: string; status: string; trigger: string; started_at: string; finished_at: string | null } | null;
  worker_heartbeat_age_s: number | null;
  queue_length: number | null;
  records: Record<string, number>;
  failed_sources: number;
  duplicate_rate_7d: number;
  verification_failures_24h: number;
  target_progress: { published_today: number; target: number };
};

export type Source = {
  id: string;
  kind: string;
  identifier: string;
  company_name: string;
  enabled: boolean;
  priority: number;
  terms_url: string | null;
  attribution_required: boolean;
  last_checked_at: string | null;
  last_status: string | null;
  last_error: string | null;
  consecutive_failures: number;
  jobs_seen_last: number;
};

export type Run = {
  id: string;
  trigger: string;
  source_id: string | null;
  status: string;
  started_at: string;
  finished_at: string | null;
  counts: Record<string, number>;
  error: string | null;
};

export type DailyReport = {
  day: string;
  target: number;
  discovered: number;
  extracted: number;
  rejected: number;
  duplicates: number;
  published: number;
  awaiting_verification: number;
  sources_ok: number;
  sources_failed: number;
  ai_failures: number;
  ai_tokens: number;
  ai_cost_usd: number;
  duration_s: number;
  runs: number;
  by_source: { source_id: string; source: string; company: string; new_records: number; published: number }[];
};

export type AiStatus = {
  provider: string;
  status: string;
  api_key: string;
  base_url: string;
  model: string;
  embed_model: string;
  today: { requests: number; tokens: number; token_budget: number; cost_usd: number; errors: number; rate_limited: number; latency_p50_ms: number | null; latency_p95_ms: number | null };
  by_status: Record<string, number>;
};

export function fmtTime(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(value)) + " UTC";
}

export function duration(start: string, end: string | null): string {
  if (!end) return "running";
  const s = Math.round((new Date(end).getTime() - new Date(start).getTime()) / 1000);
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

/** The signed-in administrator, from /api/admin/me (only with an admin session). */
export type AdminMe = { id: string; email: string; full_name: string; roles: string[]; permissions: string[] };
