# API

Base path `/api`. JSON in and out. Interactive docs at `/api/docs` outside production.

## Conventions

- **Session**: HttpOnly cookie `jo_session` (14 days; admins 8 hours).
- **CSRF**: call `GET /api/auth/csrf` once; send the `jo_csrf` cookie value as `X-CSRF-Token`
  on every POST/PUT/PATCH/DELETE. Missing or mismatched → `403 {"code":"csrf"}`.
- **Errors**: `{"detail": {"code": "...", "message": "..."}}`; validation errors use FastAPI's
  `{"detail": [{"loc": [...], "msg": "..."}]}` with status 422.
- **Rate limits** (per IP unless noted): register 10/h, login 20/15 min plus 5 failures/15 min per
  email (→ 429 `too_many_attempts`), forgot-password 10/h per IP and 3/h per email (silently),
  reset 10/h, resend verification 3/h per user, newsletter 5/h, contact 3/h.

## Endpoints

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/health` | – | `{status, database, redis}`; 503 when degraded |
| GET | `/auth/csrf` | – | sets `jo_csrf`, returns `{csrf_token}` |
| POST | `/auth/register` | – | `{email, password, full_name, role: candidate\|employer, locale}` → 201 `{status:"verification_sent"}`; identical response if the email exists |
| POST | `/auth/verify-email` | – | `{token}` → 200 or 400 `invalid_token` |
| POST | `/auth/login` | – | `{email, password}` → sets session; 401 generic, 403 suspended, 429 locked |
| POST | `/auth/logout` | – | revokes the session, 204 |
| POST | `/auth/forgot-password` | – | `{email}` → always 202 |
| POST | `/auth/reset-password` | – | `{token, password}` → 200; revokes every session |
| POST | `/auth/resend-verification` | session | 202 |
| GET | `/me` | session | `{id, email, full_name, roles, email_verified, preferred_locale, onboarding_complete}` |
| PATCH | `/me` | session | `{full_name?, preferred_locale?}` |
| DELETE | `/me` | session | `{password}` → 204; anonymises and signs out everywhere |
| POST | `/me/roles` | verified | `{role: candidate\|employer}`; admin roles only via CLI |
| GET / PUT | `/candidate/profile` | candidate, verified | PUT changes only fields present in the body; returns `completion_percent` |
| POST | `/candidate/profile/photo` | candidate | multipart `file`; PNG/JPEG/WebP by content, ≤2 MB, re-encoded to WebP ≤512 px |
| GET / PUT | `/employer/profile` | employer, verified | creates the company as `pending`; unknown fields → 422 |
| POST | `/employer/company/logo` | employer | as photo upload |
| GET | `/media/{key}` | – | `<32 hex>.webp` only |
| GET | `/jobs` | – | query: `q, location, country, company, skill, workplace, employment, exp_min, exp_max, salary_min + salary_currency, posted_within (1/7/30), category, sort (relevance/newest/salary), page (≤500), page_size (≤50)` |
| GET | `/jobs/{slug}` | – | job detail; `application_domain` is null when there is no safe URL or the job isn't open |
| GET | `/jobs/{slug}/apply` | – | records an outbound click, 302 to the original URL; 404 if none |
| GET | `/companies` | – | `q, page, page_size` |
| GET | `/companies/{slug}` | – | company with its open jobs |
| GET | `/categories` | – | taxonomy with open-job counts |
| GET | `/stats` | – | `{active_jobs, companies, countries, jobs_added_7d}`, cached 60 s |
| POST | `/newsletter` | – | `{email, locale}` → 202, double opt-in email |
| POST | `/newsletter/confirm` | – | `{token}` |
| POST | `/contact` | – | `{name, email, subject, message≤5000, website (honeypot)}` → 202 |

## Candidate endpoints (Phase 3)

All need a verified candidate session (403 otherwise) and CSRF on writes; another user's ids → 404.

| Method | Path | Notes |
|---|---|---|
| POST | `/candidate/resumes` | multipart `file` (PDF/DOCX ≤ 5 MB), form `use_ai` (default false) → 201 `{resume, extraction}`. 422 codes: `too_large`, `unsupported_type`, `encrypted`, `active_content`, `macros`, `archive_too_large`, `too_many_pages`, `infected`, `unreadable`; 503 `scan_unavailable`; 409 `resume_limit` (5); 429 after 10 uploads an hour |
| GET | `/candidate/resumes` | list |
| PATCH / DELETE | `/candidate/resumes/{id}` | `{is_primary: true}` / delete file and extraction |
| GET | `/candidate/resumes/{id}/file` | owner download, `Content-Disposition: attachment` |
| GET | `/candidate/resumes/{id}/extraction` | `{fields, sources, ai_used, ai_unavailable, scan_status, current}` |
| POST | `/candidate/resumes/{id}/apply` | `{fields: {…}, lists: {skills: add\|replace, …}}`; only these fields change; profile rules apply (422) |
| POST | `/candidate/resumes/{id}/discard` | wipes the text |
| GET | `/jobs/{slug}/match` | `{available: true, percent, factors[], matching_skills, missing_skills, note}` or `{available: false, hint: "add_skills_title"}` |
| POST | `/candidate/matches` | `{slugs ≤ 50}` → `{slug: percent \| null}` |
| GET | `/candidate/recommended` | open jobs from 30 days scoring ≥ 50, best first, with `match_percent` |
| PUT / DELETE | `/candidate/saved/{slug}` | save (open jobs only) / unsave; `GET /candidate/saved` lists with `open` |
| POST / GET | `/candidate/views/{slug}`, `/candidate/views?limit=` | recently viewed, last 50 kept |
| GET | `/candidate/applications?status=` | the candidate's own tracker |
| PUT / DELETE | `/candidate/applications/{slug}` | `{status, notes?}` |
| GET | `/candidate/summary` | saved count, applications by status, recent views, has_resume |
| GET / POST | `/candidate/alerts` | `{name, query (search filters only), frequency?, min_match?}`; at most 10 (409 `alert_limit`) |
| PATCH / DELETE | `/candidate/alerts/{id}` | |
| GET / PUT | `/candidate/notifications` | `{digest: off\|daily\|weekly, reminders, alert_default}` |
| GET | `/email/unsubscribe?token=` | preview, changes nothing |
| POST | `/email/unsubscribe` | token in the query or form body; no session or CSRF (RFC 8058 one-click); 400 `invalid_token` |

## Employer endpoints (Phase 4)

All need the `employer` role; every id is checked against the caller's own company (otherwise 404).

| Method | Path | Notes |
|---|---|---|
| GET/POST | `/api/employer/jobs` | list (status, page) / create; 201 with the job and its `status` and `review_reason` |
| GET/PUT | `/api/employer/jobs/{id}` | read / edit (every save re-runs the checks) |
| POST | `/api/employer/jobs/{id}/close` | |
| GET | `/api/employer/stats?days=7\|30\|90` | `{totals: {views, saves, apply_clicks}, jobs, series}` |
| GET | `/api/employer/history` | closed and expired jobs |
| GET | `/api/employer/team` | members, open invites (owners only), `is_owner` |
| POST/DELETE | `/api/employer/team/invites`, `/invites/{id}` | owner only; at most 20 open |
| POST | `/api/employer/team/accept {token}` | any verified user; 403 `invite_email_mismatch`, 409 `already_in_company`, 400 `invalid_invite` |
| POST | `/api/employer/team/{user_id}/owner` | owner only |
| DELETE | `/api/employer/team/{user_id}` | owner only; 409 `last_owner` |
| POST | `/api/jobs/{slug}/view` | page-view beacon, no auth, CSRF-exempt, 204 |

Errors on posting: 403 `company_rejected`, 409 `job_rejected`, 422 field errors.

## Admin sign-in and console (Phase 4)

| Method | Path | Permission |
|---|---|---|
| POST | `/api/admin/auth/login {email, password}` → `{mfa: "setup", secret, uri}` or `{mfa: "required"}` | – |
| POST | `/api/admin/auth/mfa/setup {code}`, `/api/admin/auth/mfa {code}` → admin session | – |
| GET | `/api/admin/me` (email, roles, permissions) | any admin |
| GET | `/api/admin/overview` | `overview.view` |
| GET/PATCH | `/api/admin/jobs`, `/api/admin/jobs/{id}` | `jobs.moderate` |
| POST | `/api/admin/jobs/{id}/approve\|reject {reason}\|expire\|reverify\|delete\|restore` | `jobs.moderate` |
| GET | `/api/admin/users`, `/api/admin/users/{id}` (view audited) | `users.manage` |
| POST | `/api/admin/users/{id}/suspend {reason}\|reactivate\|verify-email\|delete {reason}` | `users.manage` |
| POST | `/api/admin/users/{id}/grant-admin\|revoke-admin\|reset-mfa` | `admins.manage` |
| GET/POST, GET/PATCH | `/api/admin/companies`, `/api/admin/companies/{id}` | `companies.manage` |
| GET | `/api/admin/email/notifications`, `/suppressions`, `/templates`, `/templates/{kind}?locale=` | `email.view` |
| DELETE | `/api/admin/email/suppressions/{id}` | `email.manage` |
| GET/PUT | `/api/admin/email/users/{id}/preferences` (GET audited) | `email.view` / `email.manage` |
| GET | `/api/admin/system` | `system.view` |
| GET | `/api/admin/audit` (actor, action, target_type, target_id, from, to) | `audit.view` |

`admin` holds overview, jobs, companies, users, email and audit; `super_admin` adds `agent.control`
(the Phase 2 agent, sources, runs, records), `ai.view`, `system.view` and `admins.manage`.

## Admin endpoints (Phase 2)

All require an `admin` or `super_admin` session; every change is written to `audit_logs`.
Actions that start work answer `202 {"status": "queued", "task": "<name>"}` and run on the Celery worker.

| Method | Path | Notes |
|---|---|---|
| GET | `/admin/agent` | settings, state and health: latest run, worker heartbeat age, queue length, records by status, failed sources, 7-day duplicate rate |
| PATCH | `/admin/agent` | `{daily_target 1–5000, discovery_interval_minutes 15–1440, verify_interval_minutes 60–10080, ai_daily_token_budget 0–10,000,000}`; unknown fields → 422 |
| POST | `/admin/agent/start` · `/pause` · `/resume` · `/stop` | stop also sets a cancel flag: a running job stops at the next record |
| POST | `/admin/agent/run` | discovery over all enabled sources now; 409 `agent_not_running` when paused or stopped |
| POST | `/admin/agent/retry-failed` · `/verify` · `/dedup` | retry failed records · re-check apply links · re-check jobs held as possible duplicates |
| POST | `/admin/agent/reprocess` | `{record_ids?: uuid[] ≤1000, status?: rejected\|failed\|duplicate}` |
| GET | `/admin/sources` | `enabled, kind, q, page, page_size`; unknown `kind` → 422 |
| POST | `/admin/sources` | `{kind, identifier, company_name, company_website?, terms_url?, priority?}`; identifier `^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$`; always created disabled; 409 `source_exists` |
| PATCH | `/admin/sources/{id}` | `{enabled?, priority?}`; 409 `attribution_unsupported` when enabling a source whose terms need attribution (RemoteOK) |
| POST | `/admin/sources/{id}/run` | one source now, even if disabled; 409 `attribution_unsupported` or `agent_not_running` |
| GET | `/admin/runs`, `/admin/runs/{id}` | run history with counts; one run with its logs and per-record processing steps |
| GET | `/admin/records` | `status, source_id, page, page_size`; unknown `status` → 422 |
| GET | `/admin/ai` | provider, model, key `set`/`not set` (never the key), status (`not_configured`, `auth_failed`, `quota_exhausted`, `budget_reached`, `idle`, `ok`, `degraded`), today's requests, tokens, cost, errors, p50/p95 latency |
| PATCH | `/admin/companies/{id}/verification` | `{status: verified\|rejected, note?}`; emails the company's employers; audited (pulled forward from Phase 4) |
| GET | `/admin/reports/daily?date=YYYY-MM-DD` | target, discovered, extracted, rejected, duplicates, published, awaiting verification, sources ok/failed, AI failures, tokens and cost, duration, per source |

## CLI

```
python -m app.cli create-admin --email you@example.com --name "Your Name"   # prompts for password
ENV=test python -m app.cli e2e-fixtures                                     # refuses unless ENV=test
python -m app.cli seed-sources      # loads the 91 starter boards, disabled; safe to repeat
python -m app.cli check-sources     # fetches every source once and prints its job count
ENV=test python -m app.cli e2e-run-alerts   # tests only: publish a fixture job, send instant alerts
```
