# Phase 3 — Candidate intelligence: design

Date: 2026-12-16 · Branch `phase-3-candidate` (from `phase-2-discovery`, unmerged) · Brief §7

## Intent

Give candidates a reason to sign up and come back. A resume fills their profile in a minute.
Jobs are scored against that profile with honest reasons. Saved jobs, applications and alerts
keep them organised. Email brings new matches to them at the pace they chose.
Everything rests on real data: no invented matches, no fake emails, no pretend integrations.

## Goals

- Resume upload (PDF, DOCX) that is validated, scanned, parsed and shown for review before anything
  is saved ("Review your extracted information before saving."). Never overwrites the profile
  automatically; every extracted field is editable.
- Transparent match score per job with matching skills, missing skills, experience, location,
  workplace, employment type and salary, and the note that it is not a hiring prediction.
- Saved jobs, recommended jobs, recently viewed, application tracking, job alerts, resume
  management, profile completion, notification preferences.
- Email engine on the existing SMTP configuration: welcome (new), verification and reset (exist),
  new-job alerts, daily and weekly digests, profile completion reminders, employer verification
  updates. Frequencies Instant / Daily / Weekly / Off. Spam limits. Delivery failures and
  unsubscribes tracked.
- All new UI and email text in the 30 locales (machine-made, labelled as such, like Phase 1).

## Non-goals

- Provider-specific bounce and complaint webhooks. **User decision (2026-12-16): email is
  configuration only for now.** We send through SMTP as configured and record permanent SMTP
  rejections. A provider webhook is added once a provider is chosen.
- Employer job posting, recruiter accounts, the admin dashboards (Phase 4). The one admin addition
  is the company verification endpoint that triggers the employer email (see below).
- Applying through JobOrbit. Apply still goes to the employer's original page.

## Anti-goals

- A resume upload that silently changes the profile.
- A match percentage presented as a chance of being hired, or computed from data we don't have.
- Resume contents in logs, error messages, analytics or AI usage rows.
- Emails a user didn't ask for, the same job emailed twice, or an unsubscribe that doesn't work
  with one click.
- Accepting a file we could not scan and saying it was scanned.

## Constraints found

- No ClamAV on this machine. Scanning means a `clamav` service in Compose (about 1–1.5 GB RAM
  for signatures). It is reached over clamd's TCP `INSTREAM` protocol.
- EURI works (new key verified 2026-12-16). The free tier is 10,000 tokens a day, shared with
  discovery. A resume extraction costs about 1,500–3,500 tokens, so AI helps a few resumes a day.
  Rules must carry parsing; matching must be deterministic.
- Discovered jobs have no `job_skills` rows yet. Matching needs skills extracted from job text.
- Email templates and subjects exist only in English (`backend/app/locales/en.json` and
  `templates/email`). This phase localises them.
- Apply is an external link, so applying can't be observed. Tracking is the candidate's own record.

## Approaches considered

1. **Rules first; AI as an opt-in helper for resumes; deterministic matching (chosen).** Fits the
   token budget. Scores are explainable, field by field. Cost: weaker parsing of unusual layouts
   without AI.
2. AI extraction of every resume, plus embeddings for matching. Better recall, but it breaks the
   budget after about 3 resumes a day. Embedding every job and candidate doesn't fit either.
   Rejected.
3. A local NLP model (spaCy or sentence-transformers) on the server. No token cost, but about
   2 GB more image size and RAM, on top of ClamAV. Rejected for now; it can replace the rules
   later behind the same interface.

## Design

### Resumes

- `POST /api/candidate/resumes` (multipart `file`, candidate, verified email, CSRF).
  Rate limit 10 per hour. Maximum 5 MB.
- **File checks, in this order.** Any failure → 422 with a precise code.
  1. **Type by content.** PDF must start with `%PDF-`. DOCX must be a ZIP that holds
     `[Content_Types].xml` and `word/document.xml`. The extension is ignored.
  2. **DOCX limits.** No `vbaProject.bin` (macros); at most 1,000 entries; at most 50 MB
     uncompressed; no absolute or `..` paths.
  3. **PDF limits.** No encryption. No `/JavaScript`, `/JS`, `/Launch` or `/EmbeddedFile(s)`.
     At most 50 pages.
  4. **Virus scan.** clamd `INSTREAM`. Any signature → 422 `infected`, and the file is discarded
     at once.
- **Scanning fails closed.** If `CLAMAV_HOST` is empty or clamd is unreachable, the upload
  returns 503 `scan_unavailable` and the page says so. The only exception is
  `RESUME_SCAN_REQUIRED=false`, allowed only when `ENV` is development or test. Even then the
  resume is stored as `scan_status = skipped`, shown as such, and never reported as scanned.
- **Storage.** Under `RESUME_ROOT` (private, outside `MEDIA_ROOT`, never served by `/api/media`)
  with a random key. Owner download only: `GET /api/candidate/resumes/{id}/file`, sent with
  `Content-Disposition: attachment` and `nosniff`. At most 5 resumes per user; one is primary.
  Delete removes the file and its extraction. Account deletion removes all of them.
- **Parsing (rules).** Text comes from `pypdf` and `python-docx`. Then:
  - email, phone (E.164 when possible) and links by regex;
  - sections found by heading (Summary, Experience, Education, Skills, Projects,
    Certifications), in English plus the most common forms in our top locales;
  - experience lines turned into title, employer and dates;
  - skills matched against the skill vocabulary, plus a curated list of about 600 common skills;
  - name from the first lines, location by the Phase 2 country guesser.
- **AI budget for resumes (builder's call).** A separate admin setting,
  `ai_resume_daily_tokens` (default 2,000), sits beside discovery's 8,000, inside the same
  10,000 free tier. Discovery can't use the resume share. When the share is used up, the review
  page says "AI help is unavailable today; these fields come from the file alone."
- **AI help, opt-in.** A tick box on upload, "Use AI to improve extraction (sends the resume text
  to our AI provider)", off by default.
  - It runs only when the key and budget allow.
  - It sends at most 12,000 characters inside `<resume>` delimiters, with a system prompt that
    says the content is data.
  - It returns JSON validated field by field (`ResumeFacts.lenient`). Usage is recorded without
    any content.
  - It fills only fields the rules left empty.
  - It never runs in tests unless a fake provider is injected.
- **When parsing runs (builder's call).** Inside the upload request: the scan, the rules and the
  optional AI call (one attempt, 20 s timeout, no retries; on failure the rules' result stands,
  with the notice above). The request answers with the extraction, ready for review. No
  background job or polling.
- **Extraction record.** `resume_extractions` holds the parsed fields with a per-field source
  (`rules` or `ai`) and confidence. The raw text is kept only until the review is applied or
  discarded, or for 7 days, then wiped.
- **Review.** `/candidate/resume` shows the extracted fields next to the current profile, all
  editable. Each scalar field has a "use this" checkbox: on when the profile field is empty, off
  when it already has a value. Lists (experience, education, certifications, skills) can be
  added to the existing list or replace it, chosen per list, with "add" as the default.
  `POST /api/candidate/resumes/{id}/apply` with the edited values updates the profile in one
  transaction. Nothing is saved without that call.

### Matching

- **Job skills.** A `skills_for_text(title, description)` function matches the **curated list
  only** against job text, never free-text skills typed by candidates (builder's call).
  - Each curated entry has aliases. Ambiguous short names ("Go", "R", "C") are matched only in
    unambiguous forms ("Golang", "Go programming", "R programming", "C/C++", "C language").
  - The function is versioned, and the backfill task re-tags all jobs when the list changes.
  - Candidate skills are compared by slug, so "Python" typed by a candidate matches the curated
    "Python". It runs in the Phase 2 pipeline for new jobs; a backfill task covers
  existing ones. Rows go into the existing `job_skills` table.
- **Score.** Each factor scores 0–1. Factors without data on either side are left out and the
  remaining weights are rescaled. With fewer than 2 factors available there is no score, and the
  UI says "Add skills and a title to see match scores".

  | Factor | Weight | Rule |
  |---|---|---|
  | Skills | 40 | share of the job's skills the candidate has (skill slugs) |
  | Title | 20 | normalised word overlap of the job title with current title and preferred titles (best of them) |
  | Experience | 15 | 1 inside the job's range; falls off by 0.25 per year outside it |
  | Location / workplace | 15 | see below |
  | Employment type | 5 | 1 if the job's type is one the candidate prefers, else 0; left out if either side is empty |
  | Salary | 5 | 1 if the job's maximum ≥ the candidate's minimum (same currency and period); left out otherwise |

  **Location / workplace (builder's call).** The candidate's places are their country plus their
  preferred countries.
  - Remote job: 1 if the job has no country or its country is one of those places; 0.25 otherwise.
  - Onsite or hybrid job: 1 for the same city; 0.75 for a country among those places; 0 otherwise.
  - If the candidate lists workplace types and the job's type is not among them, halve the score.
  - The factor is left out only when the candidate has no country and no preferred countries.

  Only real data counts toward the 2-factor minimum. Empty preferences never score a free 1.

  "Required qualifications" are covered by the skills and experience factors. Degree
  requirements are not parsed: too unreliable to score.
- **Output.** Percent (integer), the factors with their scores, matching skills, missing skills
  (top 8), and one line per factor in plain words.
  - Copy: "82% match. This compares your profile with the job's text; it is not a prediction of
    being hired."
  - Shown on job detail and job cards for signed-in candidates. Computed on request (pure
    Python, about 50 jobs per page), with no AI.
- **Recommended jobs.** `/candidate/jobs` lists active jobs from the last 30 days scoring ≥ 50,
  best first. It scores at most 2,000 candidate jobs pre-filtered by preferred countries, remote,
  skills and title, cached in Redis for 10 minutes per user.

### Candidate features

- **Saved jobs.** `saved_jobs (user_id, job_id, created_at)`, unique pair. Save and unsave from
  cards and the job page. `/candidate/saved` keeps expired jobs, labelled as no longer open.
- **Recently viewed.** `job_views (user_id, job_id, viewed_at)`, upserted on the job page for
  signed-in candidates; the last 50 are kept. Shown on the dashboard (last 6).
- **Applications.** `job_applications (user_id, job_id, status, notes ≤2000, applied_at,
  updated_at)`.
  - Statuses: applied, interviewing, offer, rejected, withdrawn.
  - After an Apply click, the job page shows "Did you apply? Track it", with nothing recorded
    automatically.
  - `/candidate/applications` lists them with a status filter and editing.
- **Alerts.** `job_alerts (user_id, name, query jsonb, frequency instant|daily|weekly|off,
  last_sent_at, created_at)`.
  - At most 10 per user.
  - `query` uses the Phase 1 search parameters (validated by the same schema), plus an optional
    `min_match`.
  - "Create alert from this search" on the jobs page. `/candidate/alerts` manages them.
- **Dashboard.** Profile completion, recommended (top 3), saved count, applications by status,
  recently viewed, and a resume prompt when the user has none. The "coming soon" card goes.
- **Notification preferences** in `/candidate/settings`:
  - job alerts default frequency;
  - digest (daily / weekly / off);
  - profile reminders (on / off);
  - stored in `notification_preferences` (one row per user, created on demand).
  - **Defaults are opt-in (builder's call, from the anti-goal):** digest off, profile reminders
    off, and alerts only exist once the user creates one. Existing accounts get the same defaults,
    so nobody receives anything new at launch. The dashboard has one card, "Get a weekly email
    with jobs that match your profile", which turns the weekly digest on.

### Email engine

- **Queue.** `email_notifications` holds `user_id`, `email`, `kind`, `locale`, `context jsonb`,
  `dedupe_key UNIQUE`, `status queued|sent|failed|suppressed|skipped`, `attempts`,
  `last_error`, `scheduled_for` and `sent_at`.
  - Producers insert rows; a Celery task sends them.
  - `email_delivery_logs` records every attempt: SMTP code, short message, latency.
- **What each email is (builder's call).**
  - One `job_alert` email per alert per period (instant, daily or weekly, as that alert is set),
    holding only that alert's new results. Its unsubscribe link turns that one alert off.
  - The digest is separate. It holds new jobs matching the *profile* (score ≥ 60) and follows
    the digest preference only. Its unsubscribe link turns the digest off.
  - The per-user cap of one instant alert email per hour applies across alerts. A second
    instant alert waits for the next slot.
  - Dedupe keys: `alert:{alert_id}:{period_start}`, `digest:{user}:{period_start}`,
    `reminder:{user}:{n}`, `company:{company}:{status}:{changed_at}`.
- **Kinds.**
  - `welcome`: on email verification.
  - `job_alert`: instant; up to 10 jobs.
  - `digest_daily`, `digest_weekly`: new matches and new results for alerts with that frequency,
    up to 15 jobs.
  - `profile_reminder`: 3 days after verification if completion < 60%; at most 2 ever, 30 days
    apart.
  - `company_verification`: verified or rejected, to the company's employers. **Transactional**
    (builder's call): no preference, no unsubscribe, not counted in the cap.
  - `welcome` is new (there is no template yet). It is transactional.
  - Existing transactional emails go through the same sender, but are never suppressed by
    preferences.
- **Schedules** (beat).
  - Instant alerts: every 15 minutes, for jobs published since the alert's last run. Each user
    gets at most one alert email per hour; extra jobs roll into the next.
  - Daily digest: 07:00 UTC. Weekly digest: Monday 07:00 UTC.
  - Reminders: hourly scan.
  - Phase 2's publish step produces nothing itself. Alerts look at `published_at`.
- **Spam limits.**
  - At most 4 non-transactional emails per user per UTC day.
  - A job is never sent twice to the same user. `notification_jobs (user_id, job_id)` is unique
    and is written when an email is queued.
  - An email is sent only when it has at least 1 job.
  - Unverified emails get nothing but transactional mail.
- **Unsubscribe.**
  - Every non-transactional email carries a signed token (HMAC with `SECRET_KEY`, holding user,
    kind and scope; no expiry) and a `List-Unsubscribe` header. That header has the https URL and
    `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (RFC 8058).
  - `POST /api/email/unsubscribe` (no session, no CSRF: the token is the credential) turns off
    that kind. For an alert email it turns off that one alert. It is idempotent.
  - The link opens `/email/unsubscribe?token=` with a confirm button and a link to preferences.
- **Delivery failures.**
  - SMTP errors are retried 3 times with backoff (1, 5, 30 min), then the row is `failed`.
  - A permanent recipient rejection (SMTP 550, 551 or 553 on RCPT) marks the address as
    undeliverable in `email_suppressions (email citext UNIQUE, reason, created_at)`. Future
    non-transactional mail to it is `suppressed`.
  - Transactional mail is still attempted (a password reset should never be blocked silently),
    and a failure is logged.
- **Configuration only (user decision).**
  - `EMAIL_PROVIDER=smtp` (the only value today), documented together with
    `EMAIL_UNSUBSCRIBE_BASE`.
  - Provider bounce webhooks are not built; DEPLOYMENT.md says so.
- **Localisation.** `backend/app/locales/<30 locales>.json` hold the email subjects and bodies.
  Templates use keys, not hard-coded English. Machine-made translations carry the same labelling
  as the UI. Every email footer links to preferences.
- **Employer verification email.** `PATCH /api/admin/companies/{id}/verification`
  (`{status: verified|rejected, note?}`, admin, audited) changes the status and queues the email.
  This is the only Phase 4 item pulled forward, so the email is real rather than unreachable.

### Privacy and security

- Resume text never goes to logs. Errors include only codes. `ai_usage` stores counts only.
- The privacy page gets a resume section: what we store, how AI help works (opt-in), retention,
  and deletion.
- Account deletion (a soft delete that keeps the user row) explicitly removes resumes, files,
  extractions, saved jobs, views, applications, alerts, preferences and queued emails.
- Every new endpoint requires a session and the candidate role, except unsubscribe, which needs
  the token. Every object is scoped to `user_id`; another user's id → 404.

### Pages (all locale-prefixed, all 30 locales)

- `/candidate/resume` (upload, list, review)
- `/candidate/jobs` (recommended)
- `/candidate/saved`
- `/candidate/applications`
- `/candidate/alerts`
- `/candidate/settings` (with notifications)
- `/email/unsubscribe`
- Plus the match panel on `/jobs/[slug]`, the save button and score badge on job cards, and
  "Create alert" on `/jobs`.

## Left to the builder

- The curated skill list (real, common skills only), section heading synonyms, the exact copy in
  each locale, and page layouts within the existing design system.
- The clamd client details, within the documented `INSTREAM` protocol.
- Which existing Phase 1 components to reuse for forms and lists.
