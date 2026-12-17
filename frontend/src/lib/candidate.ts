import { ApiError } from "./api";
import type { CandidateProfile, JobCard } from "./types";

export type Resume = {
  id: string;
  original_name: string;
  mime: string;
  size_bytes: number;
  scan_status: "clean" | "skipped";
  is_primary: boolean;
  created_at: string;
  review_pending: boolean;
};

export type ExtractedFields = {
  full_name?: string | null;
  email?: string | null;
  phone?: string | null;
  country?: string | null;
  city?: string | null;
  location_text?: string | null;
  current_title?: string | null;
  summary?: string | null;
  years_experience?: number | null;
  linkedin_url?: string | null;
  github_url?: string | null;
  portfolio_url?: string | null;
  experience?: Record<string, string | boolean | null>[];
  education?: Record<string, string | number | null>[];
  certifications?: Record<string, string | number | null>[];
  projects?: Record<string, string | null>[];
  skills?: string[];
};

export type Extraction = {
  resume_id: string;
  status: "pending" | "applied" | "discarded";
  fields: ExtractedFields;
  sources: Record<string, "rules" | "ai">;
  ai_used: boolean;
  ai_unavailable: boolean;
  scan_status: "clean" | "skipped";
  current: CandidateProfile;
};

export type UploadResult = { resume: Resume; extraction: Extraction };

export type MatchFactor = { name: "skills" | "title" | "experience" | "location" | "employment" | "salary"; weight: number; score: number; detail: Record<string, string | number | null> };
export type Match =
  | { available: true; percent: number; factors: MatchFactor[]; matching_skills: string[]; missing_skills: string[]; note: string }
  | { available: false; hint: "add_skills_title" };

export type CandidateJob = JobCard & { open: boolean };
export type SavedItem = CandidateJob & { saved_at: string };
export type ViewItem = CandidateJob & { viewed_at: string };
export const APPLICATION_STATUSES = ["applied", "interviewing", "offer", "rejected", "withdrawn"] as const;
export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];
export type Application = { id: string; status: ApplicationStatus; notes: string | null; applied_at: string; updated_at: string; job: CandidateJob };

export const FREQUENCIES = ["instant", "daily", "weekly", "off"] as const;
export type Frequency = (typeof FREQUENCIES)[number];
export type JobAlert = { id: string; name: string; query: Record<string, string | number>; frequency: Frequency; min_match: number | null; last_run_at: string | null; created_at: string };
export type Preferences = { digest: "off" | "daily" | "weekly"; reminders: boolean; alert_default: "instant" | "daily" | "weekly" };
export type Summary = { saved: number; applications_by_status: Partial<Record<ApplicationStatus, number>>; recent_views: ViewItem[]; has_resume: boolean };
export type RecommendedCard = JobCard & { match_percent: number };
export type RecommendedPage = { items: RecommendedCard[]; total: number; page: number; page_size: number };

export const RESUME_ACCEPT = ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";
export const RESUME_ERRORS = ["too_large", "unsupported_type", "encrypted", "active_content", "macros", "archive_too_large", "too_many_pages", "infected", "scan_unavailable", "unreadable", "resume_limit", "rate_limited"] as const;

function csrf(): string {
  return decodeURIComponent(document.cookie.split("; ").find((c) => c.startsWith("jo_csrf="))?.split("=")[1] ?? "");
}

/** Multipart upload; the backend checks, scans and parses the file before answering. */
export async function uploadResume(file: File, useAi: boolean): Promise<UploadResult> {
  if (!csrf()) await fetch("/api/auth/csrf", { credentials: "include" });
  const data = new FormData();
  data.append("file", file);
  data.append("use_ai", useAi ? "true" : "false");
  let response: Response;
  try {
    response = await fetch("/api/candidate/resumes", { method: "POST", body: data, credentials: "include", headers: { "X-CSRF-Token": csrf() } });
  } catch {
    throw new ApiError(0, "network", "network");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const code = response.status === 429 ? "rate_limited" : body.detail?.code ?? "error";
    throw new ApiError(response.status, code, body.detail?.message ?? "");
  }
  return body as UploadResult;
}

/** Search filters from a jobs URL, as an alert query (no paging or sort). */
/** The job search filters an alert can store (backend JobSearchParams without paging and sort). */
export const ALERT_FILTERS = ["q", "location", "country", "company", "skill", "workplace", "employment", "exp_min", "exp_max", "salary_min", "salary_currency", "posted_within", "category"] as const;

export function alertQueryFrom(params: Record<string, string | string[] | undefined>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(params)) {
    if (!(ALERT_FILTERS as readonly string[]).includes(k) || v == null || v === "") continue;
    out[k] = Array.isArray(v) ? v[0] : v;
  }
  return out;
}
