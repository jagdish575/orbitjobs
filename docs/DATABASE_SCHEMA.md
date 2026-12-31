# Database schema

PostgreSQL 18. Migrations live in `backend/alembic/versions` (`0001_phase1`, `0002_job_categories`, `0003_discovery`, `0004_review_reason`, `0005_candidate`).
Extensions: `citext`, `pg_trgm`. All primary keys are UUIDs. Timestamps are `timestamptz`.

## Phase 1 tables

| Table | Purpose | Notable columns and constraints |
|---|---|---|
| `users` | accounts | `email citext UNIQUE`, `password_hash` (Argon2id), `preferred_locale`, `email_verified_at`, `status` (active/suspended/deleted), `failed_login_count`, `locked_until`, `mfa_secret` (reserved), `deleted_at` |
| `user_roles` | role grants | `role` (candidate/employer/admin/super_admin), `UNIQUE(user_id, role)` |
| `user_sessions` | sign-in sessions | `token_hash UNIQUE` (SHA-256 of the cookie value), `ip inet`, `user_agent`, `is_admin_session`, `expires_at`, `revoked_at` |
| `auth_tokens` | email verification and password reset | `purpose`, `token_hash UNIQUE`, `expires_at` (48 h / 60 min), `used_at` (single use) |
| `candidate_profiles` | candidate profile, one per user | headline, phone, country (ISO-3166 alpha-2), city, title, years, summary, `experience/education/certifications jsonb`, links, preference arrays, salary preference, availability, `photo_key`, `resume_file_key` (unused), `projects jsonb` (0005) |
| `skills` | skill vocabulary | `slug UNIQUE` (case/space-insensitive, keeps `+ # .` so C++ ≠ C) |
| `candidate_skills` | profile ↔ skill | composite PK |
| `companies` | employer organisations | `slug UNIQUE`, website, industry, country, city, description, `logo_key`, `verification_status` (unverified/pending/verified/rejected), trigram index on `name` |
| `employer_profiles` | recruiter ↔ company | PK `user_id`, `company_id`, recruiter name/title, company email |
| `job_categories` | fixed taxonomy, seeded by migration 0002 | `slug UNIQUE`, `name_key` (i18n key) — 25 categories |
| `jobs` | canonical job records | `slug UNIQUE`, title, company, description + `description_lang`, location, country, workplace/employment enums, experience range, salary range + currency + period, `application_url`, `source_url`, `canonical_url` (partial UNIQUE), `content_hash`, `status` (pending_verification/verified/active/expired/closed/rejected/needs_review), `posted_at`, `first_discovered_at`, `last_verified_at`, generated `search_vector tsvector` |
| `job_skills` | job ↔ skill | composite PK |
| `outbound_clicks` | Apply clicks | `job_id`, optional `user_id`, `ip_hash` (HMAC-SHA256 with SECRET_KEY) |
| `newsletter_subscribers` | double opt-in list | `email citext UNIQUE`, `confirm_token_hash`, `confirmed_at`, `unsubscribed_at` |
| `contact_messages` | contact form | name, email, subject, message |
| `audit_logs` | security and admin actions | `actor_id`, `action`, `target_type/id`, `details jsonb`, `ip` |

## Phase 2 tables (migration 0003)

| Table | Purpose | Notable columns and constraints |
|---|---|---|
| `job_sources` | employer job boards | `kind` (greenhouse/lever/ashby/remoteok), `identifier`, `UNIQUE(kind, identifier)`, `enabled` (default false), `priority`, `terms_url`, `attribution_required/text`, `last_checked_at`, `last_status`, `last_error`, `consecutive_failures`, `jobs_seen_last` |
| `job_source_records` | one posting as seen in a feed | `UNIQUE(source_id, external_id)`, `raw jsonb` (normalised posting), `raw_hash`, `fetched_at`, `last_seen_at`, `status` (new/extracted/ready/published/duplicate/rejected/failed/expired), `attempts`, `reject_reason`, `error`, `job_id` |
| `job_duplicates` | why a record was merged | `job_id`, `record_id`, `layer` (url/hash/fuzzy/semantic), `score` |
| `job_processing_logs` | per-record pipeline steps | `record_id`, `job_id`, `run_id`, `step`, `status`, `message` |
| `job_verification_logs` | apply-link checks | `job_id`, `http_status`, `outcome` (ok/gone/error/blocked), `detail` (error cause, ≤300 chars) |
| `agent_configurations` | single row `id = 1`, seeded | `state` (running/paused/stopped), `daily_target` 50, `discovery_interval_minutes` 180, `verify_interval_minutes` 1440, `ai_daily_token_budget` 8000, `updated_by` |
| `agent_runs` | each discovery run | `trigger`, `source_id`, `status`, `counts jsonb`, `error`, `started_at`, `finished_at` |
| `agent_logs` | run messages | `run_id`, `level`, `message`, `context jsonb` |
| `ai_usage` | every AI call | `provider`, `model`, `operation`, `status`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `latency_ms` — never the prompt, the response or the key |

`jobs` gains `published_at`, `source_id` (FK `fk_jobs_source_id`) and `external_id`, and in
migration 0004 `review_reason` (`duplicate`, `apply_blocked`, `verify_errors`; null outside `needs_review`).

## Phase 3 tables (migration 0005)

| Table | Purpose | Notable columns and constraints |
|---|---|---|
| `resumes` | uploaded files (stored under `RESUME_ROOT`, never served publicly) | `file_key UNIQUE`, `original_name`, `mime`, `size_bytes`, `scan_status` (clean/skipped), `is_primary` |
| `resume_extractions` | parsed suggestions for review | `resume_id UNIQUE`, `fields jsonb`, `sources jsonb` (rules/ai per field), `raw_text` (wiped after review or 7 days), `ai_used`, `ai_unavailable`, `status` (pending/applied/discarded) |
| `saved_jobs`, `job_views` | saved and recently viewed jobs | PK `(user_id, job_id)`; views trimmed to the last 50 |
| `job_applications` | the candidate's own tracker | `UNIQUE(user_id, job_id)`, `status` (applied/interviewing/offer/rejected/withdrawn), `notes ≤2000` |
| `job_alerts` | saved searches | `query jsonb` (search filters), `frequency` (instant/daily/weekly/off), `min_match`, `last_run_at` |
| `notification_preferences` | one row per user, opt-in defaults | `digest` off/daily/weekly (default off), `reminders` (default false), `alert_default`, `reminders_sent`, `last_reminder_at` |
| `email_notifications` | the outgoing queue | `dedupe_key UNIQUE`, `kind`, `locale`, `context jsonb`, `transactional`, `status` (queued/sent/failed/suppressed/skipped), `attempts`, `scheduled_for`, `sent_at` |
| `email_delivery_logs` | every send attempt | `smtp_code`, `message`, `latency_ms` |
| `email_suppressions` | addresses that rejected mail permanently | `email citext UNIQUE`, `reason` |
| `notification_jobs` | jobs already emailed to a user | PK `(user_id, job_id)` |

`jobs.skills_version` and `agent_configurations.ai_resume_daily_tokens` (default 2,000) are added
in the same migration.

## Phase 4 tables and columns (migration 0006)

| Table / column | Purpose |
|---|---|
| `jobs.origin` | `discovery` (default) or `employer` |
| `jobs.created_by` | the employer user who posted it (kept when they leave the team) |
| `jobs.expires_at` | employer jobs end 7–90 days after their last save; a daily task marks them `expired` |
| `jobs.review_reason` | now also `employer_unverified`, `apply_url_unreachable`, `duplicate`, `unsafe_apply_url`, `admin_rejected` |
| `jobs.status_before_delete` | lets an admin restore a soft-deleted job |
| `job_status` enum | adds `draft` (an employer job that failed a check) and `deleted` (hidden everywhere) |
| `employer_profiles.is_owner` | owners manage the company and team; existing profiles were backfilled as owners |
| `users.mfa_secret`, `users.mfa_enabled_at` | the admin's TOTP secret, encrypted (Fernet key derived from `SECRET_KEY`) |
| `recruiter_invites` | company, email, SHA-256 of the token, inviter, expiry, accepted / revoked times |
| `job_page_views (job_id, day, views)` | daily totals from the page-view beacon; no IP, user or user agent |

The downgrade turns `draft` and `deleted` jobs into `rejected` before rebuilding the enum.

## Indexes on `jobs`

GIN on `search_vector`; GIN trigram on `title`; `(status, posted_at DESC)`; `country`;
`company_id`; `category_id`; `source_url`; `content_hash`; partial unique `canonical_url`.

`search_vector` = title (weight A) + location (B) + description (C), `simple` configuration.

## Public visibility rules

- Listed in search: `status IN (active, verified)`.
- Detail page reachable: listed statuses plus `expired`, `closed` (shown with a notice, `noindex`).
- Companies listed: at least one public job, or `verification_status = verified`.

## Tables planned for later phases

Phase 5: `system_settings`, `subscription_plans`, `subscriptions`, `billing_records`,
`advertising_settings`, `social_posts`. Each arrives with the migration of the phase that uses it.

## Migrations

```
cd backend && uv run alembic upgrade head      # apply
uv run alembic downgrade -1                    # roll back one step
```
`tests/test_migrations.py` upgrades, downgrades to base and upgrades again on a scratch database.
