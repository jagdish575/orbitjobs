# Phase 2 — AI job discovery engine: design

Date: 2026-12-16 · Approved approach: starter company list (option A), shipped disabled.

## Intent

Give JobOrbit AI a steady, legal, daily flow of real jobs: the engine collects ~50 new verified,
de-duplicated jobs a day from employers' own public job boards, without an admin uploading
anything, and never invents or recycles jobs. Admins can see and control everything it does.

## Sources (decided from each source's published API docs, 2026-12-16)

| Source | Use | Why |
|---|---|---|
| Greenhouse Job Board API (`boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`) | core | public per-company feed, no auth, no reuse restriction stated |
| Lever Postings API (`api.lever.co/v0/postings/{site}?mode=json`) | core | public, docs say postings "may be scraped by third parties" |
| Ashby Posting API (`api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true`) | core | public, no reuse restriction stated |
| RemoteOK (`remoteok.com/api`) | optional adapter, off | allowed only with a followed backlink and "Remote OK" attribution on every listing |
| Remotive | excluded | terms forbid submitting its jobs to third-party job sites |
| Arbeitnow | excluded | commercial use needs a paid agreement |

Starter list: ~60 real companies whose public boards respond, verified by a live check during
the build, stored in `backend/app/data/starter_sources.json`, loaded by a CLI command, **all
disabled** until an admin enables them. Each source row records its terms URL and attribution rule.

## Goals

- Scheduled discovery (Celery beat) with a configurable daily publish target, default 50.
  Fewer is fine; never invent, never re-publish old vacancies as new.
- Raw records stored before any processing; AI outages only delay AI steps (retry queue).
- Four-layer duplicate detection; ambiguous pairs to `needs_review`; all source records kept.
- Verification and expiry: a job that disappears from its source feed becomes `expired`;
  HTTP errors alone never close a job.
- Admin controls: start / pause / resume / stop, run now, run one source, retry failed,
  reprocess, trigger dedup, trigger verification, daily target, source enable/priority,
  schedule, logs, queue status, AI usage and health, daily report.

## Non-goals (this phase)

- Scraping HTML career pages or anything behind logins, paywalls or anti-bot protection.
- Local embedding models (sentence-transformers/torch, ~2 GB): semantic dedup uses EURI
  embeddings when a key is configured; otherwise layers 1–3 run alone.
- Admin user/company management, MFA, employer job posting (Phase 4). Matching (Phase 3).

## Anti-goals

- An LLM that can write to the database, change permissions or decide publication alone.
- Merging two genuinely different roles because titles are similar (same company required,
  plus location and description evidence).
- Hammering sources: per-source rate limits, polite User-Agent, conditional skips.

## Architecture (decided)

- `backend/agents/`: `net.py` (SSRF-safe fetcher), `adapters/` (one module per source type,
  each returning normalised `RawJob`), `normalize.py` (URL canonicalisation, content hash,
  HTML→text, location/country, salary, experience, employment/workplace), `classify.py`
  (rules first), `dedup.py`, `verify.py`, `pipeline.py` (discover → store raw → extract →
  validate → dedup → classify → verify → publish), `report.py`.
- `backend/ai_engine/`: provider interface, `EuriProvider` (OpenAI-compatible HTTP via httpx,
  timeout, exponential backoff on 429/5xx, 403 quota handled as "budget exhausted"),
  `FakeProvider` for tests, usage/cost recording, Pydantic output schemas, prompts that treat
  job text strictly as data.
- `backend/workers/`: Celery app (Redis broker), beat schedule, tasks with Redis locks
  (one discovery run at a time), retries, dead-letter = record `failed` with error, retryable
  from admin.
- New tables (migration 0003): `job_sources`, `job_source_records`, `job_duplicates`,
  `job_processing_logs`, `job_verification_logs`, `agent_configurations` (single row),
  `agent_runs`, `agent_logs`, `ai_usage`.
- Admin API under `/api/admin/*` (admin or super_admin role, audited) and admin pages
  `/admin`, `/admin/agents`, `/admin/agents/runs`, `/admin/agents/sources`, `/admin/ai`.
- Compose gains `worker` and `beat` services.

## Left to the builder

Exact keyword tables for classification, prompt wording, page layouts of the admin console,
batch sizes, log retention.
