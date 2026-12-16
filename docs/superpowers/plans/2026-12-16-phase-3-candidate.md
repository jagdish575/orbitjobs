# Phase 3 — Candidate intelligence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resume upload with scan, parsing and review; explainable matching; saved jobs, views, applications and alerts; an email engine with digests, unsubscribe and delivery tracking. All in 30 locales.

**Architecture:** New backend modules `app/resume/` (file checks, clamd client, text extraction, rule parser), `app/services/matching.py`, `app/services/candidate_features.py` and `app/notifications/` (queue, sender, producers, unsubscribe tokens). Celery beat drives the producers and the sender. The Next.js candidate area gains six pages plus match, save and alert components. One migration (`0005_candidate`).

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, Celery, pypdf, python-docx, clamd over TCP (own client), the EURI provider from Phase 2, Next.js 16 + next-intl, Vitest, Playwright, Mailpit.

**Spec:** `docs/superpowers/specs/2026-12-16-phase-3-candidate-design.md`

## Global Constraints

- Resume: PDF or DOCX by content, ≤ 5 MB, ≤ 50 PDF pages, DOCX ≤ 1,000 entries and ≤ 50 MB uncompressed, no macros, no PDF JavaScript/Launch/EmbeddedFile, no encryption; at most 5 per user; upload rate limit 10/h.
- Scanning fails closed: `scan_unavailable` (503) unless `RESUME_SCAN_REQUIRED=false` and `ENV` in (development, test). Then `scan_status=skipped`, always shown.
- Copy, verbatim: "Review your extracted information before saving." and "This compares your profile with the job's text; it is not a prediction of being hired."
- Never change the profile without `POST /resumes/{id}/apply`. Never log resume text. `ai_usage` holds counts only.
- AI resume help is opt-in, default off, has its own budget `ai_resume_daily_tokens` (default 2000), makes one attempt with a 20 s timeout, sends ≤ 12,000 characters inside `<resume>` delimiters.
- Match weights: skills 40, title 20, experience 15, location/workplace 15, employment 5, salary 5. No score with fewer than 2 factors that have data.
- Email defaults: digest off, reminders off; alerts only when created. At most 4 non-transactional emails per user per UTC day; at most 1 instant alert email per user per hour; never the same job twice to one user; never an email with 0 jobs.
- Transactional (never suppressed by preferences, no unsubscribe): verify, reset, account_exists, password_changed, account_deleted, newsletter_confirm, contact_received, welcome, company_verification.
- RFC 8058: `List-Unsubscribe: <https://…/api/email/unsubscribe?token=…>` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click` on every non-transactional email.
- Email is configuration only: `EMAIL_PROVIDER=smtp`. No provider webhooks.
- All new UI strings and email bodies in all 30 locales; the existing i18n completeness test must pass.

## Review Focus

- A candidate with an empty profile (no skills, no title, no country) sees no score and the "Add skills and a title" hint, never "0% match" — tested in Task 7.
- A DOCX zip bomb, a `.docm` renamed `.docx`, a PDF with `/JavaScript`, an encrypted PDF, and a PNG renamed `.pdf` are all refused with distinct codes and leave no file on disk — tested in Task 3.
- clamd down at upload time → 503 `scan_unavailable`, nothing stored — tested in Task 3/6.
- An unsubscribe token for user A cannot change user B's settings, and an edited token is rejected — tested in Task 10.
- Two instant alerts matching the same job produce one email that mentions it once; a second producer run sends nothing new — tested in Task 11.

---

### Task 1: Schema, settings and account cleanup

**Files:** Create `backend/alembic/versions/0005_candidate.py`, `backend/app/models/candidate.py`, `backend/app/models/notification.py`; modify `backend/app/models/__init__.py`, `backend/app/models/discovery.py` (`AgentConfiguration.ai_resume_daily_tokens` int default 2000), `backend/app/core/config.py`, `backend/app/services/auth.py` (`delete_account`), `.env.example`; Test `backend/tests/test_candidate_models.py`.

**Interfaces — Produces:**
- `Resume(id, user_id, file_key str(100), original_name str(200), mime str(80), size_bytes, scan_status clean|skipped, is_primary bool, created_at)`.
- `ResumeExtraction(id, resume_id UNIQUE, fields jsonb, sources jsonb, raw_text text|null, ai_used bool, ai_unavailable bool, status pending|applied|discarded, created_at, wiped_at)`.
- `SavedJob(user_id, job_id, created_at)` (PK pair), `JobView(user_id, job_id, viewed_at)` (PK pair).
- `JobApplication(id, user_id, job_id, status applied|interviewing|offer|rejected|withdrawn, notes str(2000), applied_at, updated_at, UNIQUE(user_id, job_id))`.
- `JobAlert(id, user_id, name str(80), query jsonb, frequency instant|daily|weekly|off, min_match int|null, last_run_at, created_at)`.
- `NotificationPreference(user_id PK, digest off|daily|weekly default off, reminders bool default false, alert_default instant|daily|weekly default daily, reminders_sent int 0, last_reminder_at)`.
- `EmailNotification(id, user_id|null, email citext, kind str(30), locale, context jsonb, dedupe_key UNIQUE, status queued|sent|failed|suppressed|skipped, attempts, last_error str(300), scheduled_for, sent_at, created_at)`, `EmailDeliveryLog(id, notification_id, smtp_code int|null, message str(300), latency_ms, created_at)`, `EmailSuppression(email citext UNIQUE, reason, created_at)`, `NotificationJob(user_id, job_id, notification_id, PK(user_id, job_id))`.
- `CandidateProfile.projects jsonb default []` (`[{name, description, url?}]`), with `CandidateProfileIn/Out` and the profile builder gaining a Projects list (the brief extracts projects; the profile had nowhere to keep them).
- Settings: `CLAMAV_HOST=""`, `CLAMAV_PORT=3310`, `RESUME_SCAN_REQUIRED=True`, `RESUME_ROOT="./private/resumes"`, `EMAIL_PROVIDER="smtp"`, `EMAIL_UNSUBSCRIBE_BASE=""` (empty → `FRONTEND_ORIGIN`).
- `delete_account` returns media keys plus resume file keys and deletes all rows above for the user.

- [ ] **Step 1:** tests: `test_unique_saved_job`, `test_application_unique_per_job`, `test_dedupe_key_unique`, `test_preferences_default_opt_in` (digest "off", reminders False), `test_delete_account_removes_candidate_data` (creates one row of each type, calls `delete_account`, asserts none remain and the resume key is in the returned list), `test_scan_not_required_only_in_dev_and_test` (a `Settings(ENV="production", RESUME_SCAN_REQUIRED=False)` raises `ValueError`).
- [ ] **Step 2:** Run `cd backend && uv run pytest tests/test_candidate_models.py -q`. Expected: FAIL (import errors).
- [ ] **Step 3:** Implement models, migration (upgrade/downgrade, enums dropped on downgrade), settings validator, `delete_account` additions.
- [ ] **Step 4:** Run the same plus `tests/test_migrations.py`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: candidate and notification schema`.

### Task 2: Curated skills and job tagging

**Files:** Create `backend/app/data/skills.json` (about 600 real skills: `{"name","slug","aliases":[]}`), `backend/app/resume/skills.py`; modify `backend/agents/pipeline.py` (tag new jobs), `backend/workers/tasks.py` (`tag_job_skills_task`), `backend/workers/celery_app.py`; Test `backend/tests/test_skills.py`.

**Interfaces — Produces:** `SKILLS_VERSION: int`; `skills_for_text(title: str, text: str) -> list[str]` (slugs); `ensure_skill_rows(db, slugs) -> list[Skill]`; `tag_job(db, job) -> None` (replaces the job's `job_skills`); Celery `workers.tasks.tag_job_skills_task(limit=2000)` re-tags jobs whose `skills_version` (new `jobs.skills_version int` column, added in migration 0005) is behind.

- [ ] **Step 1:** tests: "Senior Python engineer with Django, PostgreSQL and Kubernetes" → {python, django, postgresql, kubernetes}; "Let's go to the office" → no `go`; "Golang developer" → `go`; "C/C++ firmware" → {c, cpp}; "R programming for statistics" → `r`; "React.js and Node.js" → {react, nodejs}; a candidate-typed skill "Excelente actitud" is never added to job tags; `test_pipeline_tags_new_jobs`; `test_backfill_retags_old_version`.
- [ ] **Step 2:** Run `uv run pytest tests/test_skills.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement with word-boundary regexes built once from aliases, case-insensitive except entries marked `"case": true`. Ambiguous names carry only unambiguous aliases.
- [ ] **Step 4:** Run `tests/test_skills.py tests/test_pipeline.py`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: curated skills and job skill tagging`.

### Task 3: Resume file checks and virus scan

**Files:** Create `backend/app/resume/files.py`, `backend/app/resume/clamav.py`; Test `backend/tests/test_resume_files.py`, fixtures under `backend/tests/fixtures/resumes/` (generated in the test from bytes, nothing downloaded).

**Interfaces — Produces:**
- `ResumeFileError(code)` with codes `too_large`, `unsupported_type`, `encrypted`, `active_content`, `macros`, `archive_too_large`, `too_many_pages`, `infected`, `scan_unavailable`.
- `sniff(data: bytes) -> Literal["pdf","docx"]`; `check_file(data: bytes) -> str` (kind; raises).
- `ClamdScanner(host, port, timeout=10).scan(data) -> None` (raises `infected` / `scan_unavailable`; speaks `zINSTREAM\0`, 4-byte big-endian chunk lengths, a 0-length terminator, and expects `stream: OK` or `… FOUND`).
- `get_scanner(settings) -> Scanner | None`. None only when scanning is not required.
- `store_resume(data, kind) -> str` (key under `RESUME_ROOT`, mode 0600).

- [ ] **Step 1:** tests:
  - a minimal valid PDF and a DOCX built with python-docx pass;
  - 5 MB + 1 → `too_large`;
  - PNG bytes named `.pdf` → `unsupported_type`;
  - a PDF containing `/JavaScript` → `active_content`;
  - an encrypted PDF (pypdf `encrypt`) → `encrypted`;
  - a DOCX with `word/vbaProject.bin` → `macros`;
  - a zip whose entries declare 60 MB uncompressed → `archive_too_large`;
  - against a fake clamd socket server on localhost: `stream: Eicar-Signature FOUND` → `infected`, `OK` passes, a closed port → `scan_unavailable`;
  - `get_scanner` with an empty host and the scan required → raises `scan_unavailable`.
- [ ] **Step 2:** Run `uv run pytest tests/test_resume_files.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Add `pypdf` and `python-docx` with `uv add`. Read zip entry sizes from headers, never by extracting.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: resume file validation and clamd scanning`.

### Task 4: Resume text extraction and rule parser

**Files:** Create `backend/app/resume/parse.py`; Test `backend/tests/test_resume_parse.py`.

**Interfaces — Produces:**
- `extract_text(data: bytes, kind) -> str` (≤ 200,000 chars).
- `parse_resume(text: str) -> ParsedResume` (dataclass), with fields:
  - `full_name, email, phone, location_text, country, current_title, summary, years_experience`;
  - `experience: list[{title, company, start, end, description}]`;
  - `education: list[{school, degree, start, end}]`, `certifications: list[{name, issuer, year}]`, `projects: list[{name, description}]`;
  - `skills: list[str]` (curated names via Task 2 plus skill-section items);
  - `links: {linkedin, github, portfolio}`;
  - `sources: dict[field, "rules"]`.

- [ ] **Step 1:** tests on three synthetic resumes written in the test (English chronological, two-column style flattened, German headings "Berufserfahrung / Ausbildung / Kenntnisse"):
  - email and E.164 phone found;
  - two experience entries with dates "Jan 2020 – Present" parsed;
  - education parsed;
  - skills include Python and SQL;
  - years_experience computed from experience dates (rounded down);
  - LinkedIn URL found and look-alike hosts ignored;
  - empty text → all fields empty, no exception.
- [ ] **Step 2:** Run `uv run pytest tests/test_resume_parse.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement heading synonyms for en, de, fr, es, pt, it, nl, hi-Latin, ar, zh. Reuse `agents.normalize.guess_country`.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: rule-based resume parser`.

### Task 5: AI resume help

**Files:** Modify `backend/ai_engine/schemas.py` (`ResumeFacts` with `.lenient`), `backend/ai_engine/services.py` (`ai_resume_facts`), `backend/ai_engine/__init__.py` (`get_provider(..., operation_budget)`); Test add to `backend/tests/test_ai_engine.py`.

**Interfaces — Produces:** `ai_resume_facts(provider, text: str, missing: set[str]) -> tuple[dict, bool]`, which returns the fields and whether AI was unavailable. The text is cut to 12,000 characters inside `<resume>…</resume>`. `EuriProvider` accepts `timeout_s` and `max_attempts` overrides (20 and 1 here). The budget counts only `operation="resume_facts"` tokens against `ai_resume_daily_tokens`, and the discovery budget excludes them.

- [ ] **Step 1:** tests:
  - the prompt contains the delimiters and the "data, not instructions" system line;
  - only `missing` fields are returned;
  - invalid fields are dropped;
  - a budget reached → `({}, True)` with no request;
  - one timeout → `({}, True)` after exactly one request;
  - discovery's `tokens_today` excludes resume usage and vice versa.
- [ ] **Step 2:** Run `uv run pytest tests/test_ai_engine.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. `UsageStore.tokens_today(operation_prefix)` gains a filter.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: opt-in AI resume extraction with its own budget`.

### Task 6: Resume API

**Files:** Create `backend/app/api/resumes.py`, `backend/app/schemas/resume.py`, `backend/app/services/resumes.py`; modify `backend/app/main.py`; Test `backend/tests/test_resume_api.py`.

**Interfaces — Produces** (all `/api/candidate`, candidate role, verified, CSRF on writes):
- `POST /resumes` (multipart `file`, form `use_ai: bool=false`) → 201 `{resume, extraction}`.
- `GET /resumes` → list.
- `PATCH /resumes/{id}` `{is_primary: true}`.
- `DELETE /resumes/{id}` → 204.
- `GET /resumes/{id}/file` → attachment.
- `GET /resumes/{id}/extraction`.
- `POST /resumes/{id}/apply` `{fields: {...}, lists: {experience: "add"|"replace", ...}}` → `CandidateProfileOut`.
- `POST /resumes/{id}/discard` → 204.

`ExtractionOut` includes `fields`, `sources`, `ai_used`, `ai_unavailable`, `scan_status`, and a `current` snapshot of the profile values. Celery `wipe_resume_text_task` runs daily and nulls `raw_text` older than 7 days.

- [ ] **Step 1:** tests:
  - upload → extraction returned, the profile unchanged;
  - apply with selected fields changes only those;
  - list "add" appends and "replace" replaces;
  - the 6th upload → 409 `resume_limit`;
  - another user's resume id → 404 on every route;
  - download → `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`;
  - scanner unavailable → 503 and no row or file;
  - a log capture during upload contains no resume text (assert a unique marker string from the file never appears in captured logs);
  - the 11th upload in an hour → 429;
  - an employer-only user → 403;
  - delete removes the file from disk.
- [ ] **Step 2:** Run `uv run pytest tests/test_resume_api.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Inject the scanner through a dependency (`get_resume_scanner`) so tests use the fake server or skip.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: resume upload, review and apply API`.

### Task 7: Matching

**Files:** Create `backend/app/services/matching.py`, `backend/app/schemas/matching.py`; modify `backend/app/api/jobs.py` and `backend/app/api/candidate.py`; Test `backend/tests/test_matching.py`.

**Interfaces — Produces:**
- `MatchResult(percent: int, factors: list[Factor(name, weight, score, line)], matching_skills, missing_skills)`.
- `score_job(profile_view: ProfileView, job: Job) -> MatchResult | None`, where `ProfileView` holds skill slugs, titles, years, country, city, preferred countries, workplace and employment types, salary min, currency and period.
- Endpoints:
  - `GET /api/jobs/{slug}/match` (candidate) → `MatchOut | {available: false, hint: "add_skills_title"}`;
  - `POST /api/candidate/matches {slugs: ≤50}` → `{slug: percent|null}`;
  - `GET /api/candidate/recommended?page` → job cards with `match_percent`, score ≥ 50, last 30 days, ≤ 2,000 pre-filtered, Redis cache 600 s keyed by user and profile `updated_at`.

- [ ] **Step 1:** tests:
  - 6 of 8 skills, title equal, experience in range, remote and same country → percent from the weights (exact expected value computed in the test);
  - an empty profile → None;
  - only a title → None (1 factor);
  - remote job with no country → location 1;
  - onsite job abroad, not preferred → 0;
  - workplace mismatch halves the score;
  - employment left out when the candidate has no preference;
  - salary in another currency left out;
  - missing skills capped at 8;
  - recommended excludes expired and < 50;
  - the match endpoint for a non-candidate → 403;
  - the copy constant equals the spec text.
- [ ] **Step 2:** Run `uv run pytest tests/test_matching.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement as pure functions. Title tokens reuse `agents.dedup._tokens`, moved to `app/core/text.py` as `title_tokens`.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: explainable job matching and recommendations`.

### Task 8: Saved jobs, views and applications

**Files:** Create `backend/app/services/candidate_features.py`, `backend/app/api/candidate_jobs.py`, `backend/app/schemas/candidate_jobs.py`; Test `backend/tests/test_candidate_jobs.py`.

**Interfaces — Produces:**
- `PUT/DELETE /api/candidate/saved/{slug}`; `GET /api/candidate/saved` (includes expired jobs with `open: false`).
- `POST /api/candidate/views/{slug}` (keeps the last 50); `GET /api/candidate/views?limit=6`.
- `GET /api/candidate/applications?status=`; `PUT /api/candidate/applications/{slug} {status, notes?}`; `DELETE /api/candidate/applications/{slug}`.
- `GET /api/candidate/summary` → `{saved, applications_by_status, recent_views, has_resume}`.

- [ ] **Step 1:** tests: idempotent save; unsave; the 51st view drops the oldest; an expired saved job is listed with `open: false`; application status validated (422 on "hired"); notes > 2000 → 422; another user can't see them; summary counts.
- [ ] **Step 2:** Run `uv run pytest tests/test_candidate_jobs.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: saved jobs, recently viewed and application tracking`.

### Task 9: Alerts and notification preferences

**Files:** Create `backend/app/api/alerts.py`, `backend/app/schemas/alerts.py`; Test `backend/tests/test_alerts_api.py`.

**Interfaces — Produces:** `GET/POST /api/candidate/alerts`, `PATCH/DELETE /api/candidate/alerts/{id}`. The `query` is validated by `JobSearchParams` (page, page_size and sort stripped), `min_match` is 0–100, and there are at most 10 alerts (409 `alert_limit`). `GET/PUT /api/candidate/notifications` → `NotificationPreference` fields (`digest`, `reminders`, `alert_default`).

- [ ] **Step 1:** tests: an invalid query (posted_within=3) → 422; the 11th alert → 409; the default frequency comes from preferences; another user's alert → 404; preferences default opt-in and update.
- [ ] **Step 2:** Run `uv run pytest tests/test_alerts_api.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5:** Commit `feat: job alerts and notification preferences`.

### Task 10: Email engine core, localisation and unsubscribe

**Files:**
- Create `backend/app/notifications/{__init__,queue,sender,tokens}.py`, `backend/app/api/email.py`, the locale files `backend/app/locales/<29 locales>.json`, and templates `welcome`, `job_alert`, `digest`, `profile_reminder`, `company_verification` (`.html`/`.txt`, key-driven).
- Modify `backend/app/core/email.py` (headers, locale bodies, `send` returns an SMTP outcome), `backend/app/api/auth.py` (welcome on verify), `backend/app/api/admin.py` (`PATCH /admin/companies/{id}/verification`), `backend/workers/tasks.py` (`send_queued_emails_task`), `backend/workers/celery_app.py`.
- Test `backend/tests/test_notifications.py` and `backend/tests/test_email_i18n.py`.

**Interfaces — Produces:**
- `enqueue(db, *, user, kind, context, dedupe_key, transactional=False) -> EmailNotification | None`. It returns None and writes `skipped` when deduped, over the cap, unverified or suppressed (non-transactional).
- `make_token(user_id, kind, scope) -> str`; `read_token(token) -> (user_id, kind, scope)`, raising `ValueError` on a bad signature.
- `send_queued_emails_task(batch=100)`:
  - retries at 1, 5 and 30 minutes via `scheduled_for`;
  - 550, 551 or 553 → `EmailSuppression` and `failed`;
  - a log row per attempt.
- `POST /api/email/unsubscribe` takes `token` from the form body or query (RFC 8058 sends `List-Unsubscribe=One-Click` as form data), answers 200 `{kind, scope}`, and is idempotent. `GET /api/email/unsubscribe?token=` reads the token without changing anything.
- `render(template, locale, context)` takes subject and body strings from `locales/<locale>.json` and falls back to `en`.

- [ ] **Step 1:** tests:
  - the same dedupe key twice → one row;
  - the 5th non-transactional email in a day → `skipped`;
  - a suppressed address skips a digest but still sends a reset;
  - an unverified user gets no digest;
  - an SMTP 550 (fake SMTP server raising `SMTPRecipientsRefused`) → suppression;
  - a 451 → retried, then failed after 3 attempts;
  - `List-Unsubscribe` and `-Post` headers present on a digest and absent on a reset;
  - a token for user A can't touch B (the scope is checked against the alert owner);
  - a tampered token → 400;
  - a one-click POST with form data works without a session or CSRF;
  - welcome is sent on verification;
  - admin verification → a `company_verification` email to each employer, audited;
  - i18n: every locale file has every key in `en.json`, placeholders are preserved, and each locale is < 15% identical to English.
- [ ] **Step 2:** Run `uv run pytest tests/test_notifications.py tests/test_email_i18n.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Existing transactional calls switch to `enqueue(..., transactional=True)` plus an immediate send attempt in the request, so their behaviour stays the same.
- [ ] **Step 4:** Run them plus `tests/test_auth*.py`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: email queue, delivery tracking, unsubscribe and localised emails`.

### Task 11: Producers and schedules

**Files:** Create `backend/app/notifications/producers.py`; modify `backend/workers/tasks.py` and `backend/workers/celery_app.py`; Test `backend/tests/test_producers.py`.

**Interfaces — Produces:**
- `run_alerts(db, frequency, now) -> int`;
- `run_digests(db, period: daily|weekly, now) -> int`;
- `run_reminders(db, now) -> int`;
- Celery tasks `alerts_instant_task` (every 15 min), `alerts_daily_task` and `digest_daily_task` (07:00 UTC), `alerts_weekly_task` and `digest_weekly_task` (Mon 07:00), `reminders_task` (hourly), `wipe_resume_text_task` (daily 03:00).

Rules:
- An alert takes jobs `published_at > last_run_at` that match its query through `job_search.search` filters and, when set, `min_match`. It excludes jobs already in `NotificationJob` for that user and sends at most 10, then sets `last_run_at` even when nothing is sent.
- The digest takes jobs from the period with score ≥ 60, at most 15.
- A reminder goes out only when `reminders` is on and completion < 60%, at most 2 in total, 30 days apart, ≥ 3 days after verification.

- [ ] **Step 1:** tests:
  - two instant alerts matching one job → one email for the first alert and none for the second (the job is already sent);
  - a rerun → 0;
  - the hourly cap defers the second alert's email to the next run;
  - an off alert never runs;
  - a digest with no matches → no email;
  - the digest respects the off default;
  - a reminder is not sent when preferences are the default (off);
  - with reminders on, they are sent at most twice and 30 days apart;
  - the beat schedule contains every task with the right crontab.
- [ ] **Step 2:** Run `uv run pytest tests/test_producers.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run it plus `tests/test_workers.py`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: alert, digest and reminder producers on schedules`.

### Task 12: Frontend — resume page and review form

**Files:** Create `frontend/src/app/[locale]/candidate/resume/page.tsx`, `frontend/src/components/resume/{resume-upload,resume-list,review-form}.tsx`, `frontend/src/lib/resume.ts`; modify `frontend/src/components/profile/candidate-nav.tsx` and `frontend/messages/*.json` (`resume.*`); Test `frontend/tests/resume.test.tsx`.

**Interfaces — Consumes:** Task 6 endpoints. **Produces:** `ReviewForm({extraction, current})` with a "use this" checkbox per scalar (on when the current value is empty), an add/replace choice per list, and every field editable; the heading text is exactly the spec copy.

- [ ] **Step 1:** tests:
  - the heading text;
  - the checkbox is off for a field that already has a value and on for an empty one;
  - only ticked fields are in the apply payload;
  - list mode defaults to "add";
  - `scan_status="skipped"` shows the "not scanned" notice;
  - `ai_unavailable` shows its notice;
  - upload errors map each code to its message (`infected`, `scan_unavailable`, `macros`, …).
- [ ] **Step 2:** Run `cd frontend && npx vitest run tests/resume.test.tsx`. Expected: FAIL.
- [ ] **Step 3:** Implement; reuse `entry-list` and `tag-input`. Add strings for all 30 locales.
- [ ] **Step 4:** Run `npx vitest run`. Expected: PASS (including i18n completeness).
- [ ] **Step 5:** Commit `feat: resume upload and review page`.

### Task 13: Frontend — matching, saved, applications, alerts, dashboard, settings, unsubscribe

**Files:**
- Create the pages `frontend/src/app/[locale]/candidate/{jobs,saved,applications,alerts}/page.tsx` and `frontend/src/app/[locale]/email/unsubscribe/page.tsx`.
- Create `frontend/src/components/candidate/{match-panel,match-badge,save-button,track-application,alert-form,alert-list,application-table,notification-settings}.tsx` and `frontend/src/lib/candidate.ts`.
- Modify `frontend/src/app/[locale]/jobs/[slug]/page.tsx`, `frontend/src/components/jobs/job-row.tsx`, `frontend/src/components/jobs/search-view.tsx` ("Create alert"), the candidate dashboard and settings pages, `candidate-nav.tsx`, and `messages/*.json`.
- Test `frontend/tests/candidate.test.tsx`.

**Interfaces — Consumes:** Tasks 7–10 endpoints.

- [ ] **Step 1:** tests:
  - `MatchPanel` shows the percent, matching and missing skills, and the not-a-prediction copy;
  - with `available:false` it shows the hint and no percent;
  - `SaveButton` toggles and rolls back on error;
  - `TrackApplication` appears only after the Apply click marker and records nothing automatically;
  - `AlertForm` refuses an empty name and offers the four frequencies;
  - `NotificationSettings` defaults show digest off;
  - the unsubscribe page confirms, then shows the kind turned off;
  - an invalid token shows the error text;
  - the dashboard "weekly email" card turns the digest on.
- [ ] **Step 2:** Run `npx vitest run tests/candidate.test.tsx`. Expected: FAIL.
- [ ] **Step 3:** Implement. Match badges load through one `POST /candidate/matches` per page. All 30 locales.
- [ ] **Step 4:** Run `npx vitest run && npm run lint && npx tsc --noEmit`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: candidate pages, matching UI and email preferences`.

### Task 14: ClamAV in Compose, privacy text, e2e, docs, live check

**Files:**
- Modify `docker-compose.yml` (`clamav` service `clamav/clamav:stable`, healthcheck, volume for signatures, the backend's `CLAMAV_HOST=clamav`) and `frontend/src/content/legal/privacy*` (the resume section).
- Modify `backend/app/cli.py` (e2e fixtures: a candidate with skills and a profile, plus 3 jobs with skills, labelled test data).
- Create `frontend/e2e/candidate.spec.ts`.
- Modify `docs/*.md` (ARCHITECTURE, DATABASE_SCHEMA, API_DOCUMENTATION, SECURITY, DEPLOYMENT, ENVIRONMENT_VARIABLES, IMPLEMENTATION_STATUS) and `docs/PROJECT_PLAN.md` (phase states).

- [ ] **Step 1:** e2e tests:
  - upload a generated PDF resume → the review shows the email → tick a field → save → the profile shows it;
  - search → save job → it appears in Saved;
  - job page shows a match percent and the copy;
  - Apply → "Track it" → the application is listed;
  - create an alert from a search;
  - trigger `alerts_instant_task` via the test-only CLI command `e2e-run-alerts` → the Mailpit inbox has the alert email with a working unsubscribe link → one click → the alert shows "off".

  The e2e backend runs with `RESUME_SCAN_REQUIRED=false` (ENV=test) unless clamd is up.
- [ ] **Step 2:** Run `npx playwright test e2e/candidate.spec.ts`. Expected: FAIL.
- [ ] **Step 3:** Implement the fixtures and CLI command. Pull and start `clamav` locally once and run the scanner test against the real clamd with the EICAR string (`pytest -m clamd`, skipped when `CLAMAV_HOST` is unset).
- [ ] **Step 4:** Run the full backend, frontend and Playwright suites, `next build`, and migrations up/down/up. Run one live AI resume extraction with the real EURI key on a synthetic resume, then check `ai_usage` holds only counts. Expected: all PASS.
- [ ] **Step 5:** Commit `test: candidate e2e; docs for Phase 3`.
