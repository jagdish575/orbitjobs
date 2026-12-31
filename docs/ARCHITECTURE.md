# Architecture

## Overview

```
Browser ──► Next.js (frontend, :3000) ──/api/* rewrite──► FastAPI (backend, :8000) ──► PostgreSQL 18
                 │  server components fetch                     │                     └► Redis 7
                 └──── BACKEND_INTERNAL_URL ───────────────────►│                        (rate limits, cache;
                                                                 └► SMTP (Mailpit in dev)  Celery broker, locks)
Celery beat ──► Celery worker ──► employer ATS feeds (Greenhouse, Lever, Ashby) via the SSRF-safe fetcher
                     └──────────► EURI AI API (optional; gap-filling and embeddings)
```

- One server, Docker Compose (decided). Services: `postgres`, `redis`, `mailpit` (dev only),
  `backend`, `frontend`, `worker`, `beat`. The `app` profile adds the four application containers.
- The browser only ever talks to its own origin. `/api/*` is rewritten to FastAPI, so the session
  cookie is first-party and CORS is not needed for the site itself.
- Server components call the backend directly over the internal network and forward the user's
  cookies (`src/lib/server-api.ts`).

## Repository layout

| Path | Purpose |
|---|---|
| `backend/app/core` | config, database, Redis, security primitives, CSRF, rate limiter, email, locales, validation helpers |
| `backend/app/models` | SQLAlchemy models (see DATABASE_SCHEMA.md) |
| `backend/app/schemas` | Pydantic request/response models |
| `backend/app/services` | business logic: auth, profiles, companies, job search, uploads, audit |
| `backend/app/api` | thin FastAPI routers |
| `backend/app/cli.py` | operator commands: `create-admin`, `e2e-fixtures`, `seed-sources`, `check-sources` |
| `backend/app/resume`, `backend/app/notifications` | resume checks, scanning, storage and parsing; email queue, sender, tokens and producers |
| `backend/app/data/skills.json` | the curated skill list used for job tags and matching |
| `backend/app/data/starter_sources.json` | 91 public employer job boards, checked live on 2026-12-16, loaded disabled |
| `backend/alembic` | migrations |
| `backend/agents` | discovery: SSRF-safe fetcher (`net.py`), source adapters, normalisation, classification, dedup, apply-link verification, the pipeline, daily report |
| `backend/ai_engine` | EURI provider (OpenAI-compatible), token budget and usage records, validated JSON schemas, disabled and fake providers |
| `backend/workers` | Celery app, beat schedule, tasks, locks and cancellation |
| `frontend/src/app/[locale]/admin` | admin console: agent controls, settings, sources, runs, AI status (English only) |
| `frontend/src/app/[locale]` | all routes, locale-prefixed |
| `frontend/src/components` | UI, layout, jobs, forms, profile, home |
| `frontend/src/lib` | API clients, schemas, formatters, filters, guards |
| `frontend/messages/<locale>.json` | UI strings, 30 locales |
| `frontend/src/content` | career articles and legal texts (English) |
| `frontend/e2e`, `frontend/tests` | Playwright and Vitest suites |

## Key decisions and trade-offs

- **Opaque server sessions over JWTs.** Sessions are random 32-byte tokens stored hashed in
  `user_sessions`; revocation (logout, password reset, account deletion) is immediate.
  Cost: one indexed lookup per authenticated request.
- **Double-submit CSRF.** Every state-changing request must echo the `jo_csrf` cookie in
  `X-CSRF-Token`. Works with SameSite=Lax cookies and plain fetch.
- **PostgreSQL search first.** `tsvector` with the language-neutral `simple` configuration plus
  `pg_trgm` word similarity and a literal substring fallback. Handles every script we support
  (tested with Arabic, Hindi, Chinese, emoji). OpenSearch is deferred until volume needs it.
- **Next.js 16 without Cache Components.** Pages read live data and cookies per request; the
  classic rendering model keeps next-intl simple. Revisit in Phase 5 performance work.
- **Translations as files, per locale.** `messages/<locale>.json` is the source of truth. A test
  enforces identical key sets, preserved placeholders and rich-text tags, and that each locale is
  actually translated (<15% identical to English).
- **Apply is a plain link** to `/api/jobs/{slug}/apply`, which records the click (IP stored only
  as an HMAC) and answers 302 to the stored original URL. Only `http`/`https` URLs on currently
  open jobs are ever redirected to.
- **Employer data before admin tooling.** Employers create a company in `pending` state; only an
  administrator (Phase 4) can verify it. Employers cannot set verification fields (422).

## Discovery (Phase 2)

```
beat (every 15 min) → discovery_tick → run_discovery (Redis lock: one run at a time)
  for each enabled source, by priority:
    adapter fetch (JSON feed) → normalise → upsert job_source_records (raw kept)
    postings that vanished from a feed → their jobs expire, published or not
    a feed that comes back empty, or whose items mostly no longer parse → source error, nothing expires
  for each new record (savepoint per record, 3 attempts before "failed"):
    validate (title, apply URL is public http(s), description ≥ 120 chars)
    → dedup: canonical URL → content hash → same title + same location + similar description
             → embeddings (cosine ≥ 0.95, only when AI is configured); all layers need the same company
    → classify by rules (category, seniority, workplace, employment, salary, experience)
    → AI fills only the gaps, within the daily token budget
    → job saved as pending_verification
publish (every 30 min and after each run): newest first, up to the daily target (default 50, UTC day)
  apply link fetched → ok: active · 404/410: rejected · error: tried again next time, 3 in a row: needs_review
  unsafe or blocked link: needs_review
verify (hourly): active jobs re-checked after verify_interval_minutes; 2 × gone → expired; 3 × error → needs_review
```

- **Raw first.** Records are stored before extraction, so an AI outage only delays gap-filling;
  nothing waits on it and nothing is invented when it is off.
- **Target, not quota.** If fewer valid new jobs exist, fewer are published. Old vacancies are
  never recycled to make up the number.
- **Sources ship disabled.** An admin reads each board's terms and switches it on.
  RemoteOK requires attribution on every listing, which job pages do not show yet, so it cannot be enabled.
- **Controls.** Pause and stop both end a running discovery at the next record boundary (Redis
  cancel flag plus the state in `agent_configurations`), never in the middle of writing a job.
  Manual runs are refused (409) unless the agent is running.
- **Review reasons.** A job in `needs_review` records why (`duplicate`, `apply_blocked`,
  `verify_errors`); the duplicate re-check only touches `duplicate`.
- **Companies.** Discovered jobs attach to a company that discovery created, or to an employer
  company an admin has verified, never to an unverified self-registered one with the same name.
- **Time limits.** Soft limit 2 h, hard limit 3 h; the run lock and the broker's redelivery
  timeout are 4 h, so a long run is never duplicated. Runs left `running` by a crash are closed
  when the next run starts. After 3 AI calls in a row fail, the run stops calling AI.
- **The LLM only returns data.** Its JSON is validated field by field; it never runs SQL,
  changes permissions or deletes jobs.

## Employer and admin (Phase 4)

- **Employer jobs** go through `app/services/employer_jobs.py`: the same checks as discovered
  jobs (`find_duplicate`, canonical apply URL across all jobs, `verify_apply_url`, `tag_job`), then
  the company's status decides: verified → `active`, otherwise `needs_review`, a failed check →
  `draft` with its reason. `set_company_status` moves a company's employer jobs with it; the
  employer profile update calls it when a verified company changes its name or website.
- **Team** (`app/services/team.py`): owners and recruiters share one company; invites are hashed
  tokens; the last owner can't be removed.
- **Analytics** (`app/services/employer_stats.py`): page views come from a beacon on open job
  pages into `job_page_views` (daily totals); saves and Apply clicks come from the Phase 3 tables.
- **Admin access**: `app/core/permissions.py` maps roles to permissions; `require_permission`
  needs an admin session from `/api/admin/auth/*` (TOTP in `app/core/mfa.py`). Console routes live
  in `app/api/admin_console.py` with services `admin_jobs`, `admin_users`, `admin_system`.
- **Frontend**: `/admin/login` sits outside the console route group `admin/(console)/`, whose
  layout calls `requireAdminSession`. The console is English; employer pages use the 30 locales
  (`employerArea` namespace).

## Candidate intelligence (Phase 3)

```
upload ─► content checks (PDF/DOCX by bytes; no scripts, macros, encryption, zip bombs)
       ─► ClamAV (clamd INSTREAM; refused with 503 while it is down) ─► private file store
       ─► text (pypdf / python-docx) ─► rule parser (sections in ~10 languages, curated skills)
       ─► optional AI help (opt-in per upload, own 2,000-token budget, one 20 s attempt)
       ─► extraction shown for review ─► only ticked fields are written to the profile
```

- **Skills.** 735 curated skills with aliases (`app/data/skills.json`). Only these tag jobs, at the
  end of each discovery run. Sentences repeated across most of a company's jobs (footers, legal
  text) are ignored, so they never become requirements.
- **Matching** (`app/services/matching.py`) is pure Python: skills 40, title 20, experience 15,
  location/workplace 15, employment 5, salary 5. A factor needs data on both sides; with fewer
  than two factors there is no score. Recommendations score the 2,000 newest open jobs and are
  cached in Redis for 10 minutes per profile.
- **Email engine** (`app/notifications/`): producers queue rows in `email_notifications` with a
  dedupe key; a Celery task sends them every minute, logs each attempt, retries after 1, 5 and
  30 minutes, and suppresses an address after a 550/551/553 rejection. Account mail is sent
  straight away; everything else is opt-in, capped at 4 a day, never repeats a job, and carries a
  one-click unsubscribe (RFC 8058). Bodies come from `backend/app/locales/<locale>.json`.
- **Schedules (UTC):** emails every minute, instant alerts every 15 minutes, daily alerts and
  digests 07:00, weekly Monday 07:00, reminders hourly, resume text wipe 03:00, skill backfill
  04:00.
