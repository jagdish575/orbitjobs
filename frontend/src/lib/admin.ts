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

export type Overview = {
  users: { by_role: Record<string, number>; by_status: Record<string, number> };
  companies: Record<string, number>;
  jobs: { by_status: Record<string, number>; pending_review: number; duplicates: number };
  job_page_views_30d: number;
  apply_clicks_30d: number;
  email_7d: { sent: number; failed: number; suppressed: number };
  discovery_today: { runs: number; discovered: number; published: number; duplicates: number; rejected: number };
  series: { day: string; views: number; apply_clicks: number }[];
};

export type AdminJobRow = {
  id: string;
  slug: string;
  title: string;
  company: { name: string; slug: string };
  status: string;
  review_reason: string | null;
  origin: string;
  source_id: string | null;
  first_discovered_at: string;
  published_at: string | null;
};

export type AdminJob = AdminJobRow & {
  description: string | null;
  location_text: string | null;
  country: string | null;
  city: string | null;
  workplace_type: string | null;
  employment_type: string | null;
  experience_min: number | null;
  experience_max: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  application_url: string | null;
  source_url: string | null;
  category: string | null;
  skills: string[];
  expires_at: string | null;
  last_verified_at: string | null;
  status_before_delete: string | null;
};

export type AdminJobDetail = {
  job: AdminJob;
  source_record: { id: string; external_id: string; status: string; reject_reason: string | null; fetched_at: string; last_seen_at: string } | null;
  processing_logs: { step: string; status: string; message: string | null; created_at: string }[];
  verification_logs: { outcome: string; http_status: number | null; detail: string | null; checked_at: string }[];
  duplicates: { record_id: string; layer: string; score: number; created_at: string }[];
};

export const JOB_STATUSES = ["pending_verification", "verified", "active", "needs_review", "draft", "expired", "closed", "rejected", "deleted"] as const;

/** "needs_review" -> "needs review" */
export function words(value: string | null | undefined): string {
  return (value ?? "").replace(/_/g, " ");
}

export type AdminUser = {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
  status: string;
  email_verified: boolean;
  mfa_enabled: boolean;
  created_at: string;
};

export type AuditEntry = {
  id?: string;
  action: string;
  actor_id: string | null;
  actor_email?: string | null;
  target_type: string | null;
  target_id: string | null;
  details: Record<string, unknown>;
  ip?: string | null;
  created_at: string;
};

export type AdminUserDetail = {
  user: AdminUser & { preferred_locale: string | null; deleted_at: string | null };
  company: { id: string; name: string; is_owner: boolean } | null;
  audit: AuditEntry[];
};

export type AdminCompany = {
  id: string;
  slug: string;
  name: string;
  website: string | null;
  industry: string | null;
  country: string | null;
  city: string | null;
  description: string | null;
  verification_status: string;
  open_jobs: number;
  created_at: string;
};

export type AdminCompanyDetail = {
  company: AdminCompany;
  vacancies: { id: string; slug: string; title: string; status: string; origin: string; published_at: string | null }[];
  sources: { id: string; kind: string; identifier: string; enabled: boolean }[];
  team: { user_id: string; email: string; name: string; is_owner: boolean }[];
};

type Part = { status: string };
export type SystemStatus = {
  database: Part & { size_bytes?: number; tables?: Record<string, number> };
  redis: Part & { used_memory_bytes?: number };
  worker: { status: string; last_seen_s: number | null };
  queues: { celery: number | null; emails_queued: number };
  clamav: Part & { scan_required?: boolean };
  smtp: { configured: boolean; host: string; port: number; uses_login: boolean; tls: boolean };
  storage: { media_bytes: number | null; resume_bytes: number | null };
  recent_errors: {
    agent: { message: string; created_at: string }[];
    email: { kind: string; last_error: string | null; created_at: string }[];
  };
};

export function bytes(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = value;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  return i === 0 ? `${v} B` : `${v.toFixed(1)} ${units[i]}`;
}
