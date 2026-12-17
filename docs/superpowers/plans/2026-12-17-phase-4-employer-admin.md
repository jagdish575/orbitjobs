# Phase 4 — Employer dashboard and admin control centre Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Employers post, edit and close validated jobs, see real traffic, and run a recruiter team.
- Administrators get an audited, MFA-protected console covering jobs, users, companies, email, the agent, AI and the system.

**Architecture:**
- **Backend.** New modules:
  - `app/core/permissions.py` (role → permission map, `require_permission`);
  - `app/core/mfa.py` (TOTP plus a Fernet-encrypted secret);
  - `app/services/employer_jobs.py` (validation and moderation);
  - `app/services/team.py`;
  - routers `employer_jobs`, `team`, `admin_auth`, `admin_console`.
- **Data.** One migration, `0006_employer_admin`. A beacon counts job page views per day.
- **Frontend.** The admin console gains a separate login and sections; the employer area gains jobs, analytics and team.

**Tech Stack:**
- FastAPI, SQLAlchemy 2, Alembic, Celery, pyotp, cryptography (Fernet);
- Next.js 16 + next-intl, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-17-phase-4-employer-admin-design.md` (including its "Builder-check answers").

## Global Constraints

- **Moderation:**
  - A verified company's job becomes `active` when its checks pass.
  - An unverified or pending company's job becomes `needs_review` with `review_reason="employer_unverified"`.
  - A failed check sets `draft` with reason `apply_url_unreachable`, `duplicate` or `unsafe_apply_url`.
  - A rejected company gets 403 `company_rejected`.
- **Checks:**
  - required title, description ≥ 120 characters, apply URL passing `safe_external_url` and `verify_apply_url` ("ok");
  - no duplicate in the company (`find_duplicate`) and no canonical apply URL listed anywhere;
  - skills tagged with `tag_job`.
- **Employer jobs:** `origin="employer"`, `expires_at` 7–90 days (default 60). Discovered jobs are read-only to employers.
- **Roles:** `admin` and `super_admin`. Permissions exactly:
  - `admin`: `overview.view`, `jobs.moderate`, `companies.manage`, `users.manage`, `email.view`, `email.manage`, `audit.view`;
  - `super_admin`: all of the above plus `agent.control`, `ai.view`, `system.view`, `admins.manage`.
- **Admin APIs** need an admin session (`is_admin_session`), otherwise 403 `admin_session_required`. Admin sessions come only from `/api/admin/auth/*` after TOTP.
- **TOTP:** RFC 6238, 30 s, valid window ±1; 5 attempts per 10 minutes per account; the pending step lasts 5 minutes and works once.
- **Audit:** every admin change, plus views of user detail and per-user email preferences. Admin routes are limited to 300 a minute per admin.
- **No "applicants".** Employer analytics show views, saves and Apply clicks, labelled as such.
- **Language:** the admin console is English; employer pages and the `recruiter_invite` email are in 30 locales.

## Review Focus

- An employer of company A cannot read or change company B's jobs, team or stats by guessing ids. Tested in Tasks 3–5.
- An admin signed in through the public login gets 403 on every `/api/admin/*` route, including the Phase 2 agent routes. Tested in Task 2.
- A verified company that renames itself loses verification, and its live jobs go back to review. Tested in Task 3.
- Deleting a job hides it from search, detail, alerts and recommendations, and restore brings back its earlier status. Tested in Task 6.
- The last owner of a company cannot be removed or demoted, and an admin cannot suspend or revoke themselves. Tested in Tasks 4 and 7.

---

### Task 1: Schema (migration 0006)

**Files:**
- `backend/alembic/versions/0006_employer_admin.py`
- `backend/app/models/{job,company,user,misc}.py`
- new `backend/app/models/employer.py`
- `backend/app/models/__init__.py`
- tests: `backend/tests/test_phase4_models.py`

**Produces:**
- `Job.origin` (`discovery`|`employer`, default discovery), `Job.created_by` (FK users, SET NULL), `Job.expires_at`, `Job.status_before_delete`; `JobStatus.draft` and `JobStatus.deleted` (ALTER TYPE ADD VALUE).
- `EmployerProfile.is_owner` (backfilled true).
- `RecruiterInvite(id, company_id, email citext, token_hash UNIQUE, invited_by, expires_at, accepted_at, revoked_at, created_at)`.
- `JobPageView(job_id, day date, views int)`, PK `(job_id, day)`.
- `User.mfa_enabled_at`.

- [ ] Tests: defaults (`origin="discovery"`, `is_owner` default false for new rows, true for backfilled ones); unique token hash; page-view PK; migrations up/down/up (existing `test_migrations`).
- [ ] RED → implement → GREEN (`uv run pytest tests/test_phase4_models.py tests/test_migrations.py -q`) → commit `feat: phase 4 schema`.

### Task 2: Permissions, admin sessions and MFA sign-in

**Files:**
- `backend/app/core/permissions.py`, `backend/app/core/mfa.py`
- `backend/app/api/admin_auth.py`
- `backend/app/api/deps.py` (`require_permission`)
- `backend/app/api/admin.py` (switch to permissions)
- `backend/app/cli.py` (`reset-mfa --email`; e2e fixtures give the admin a test secret `E2E_ADMIN_TOTP`)
- tests: `backend/tests/test_admin_auth.py`

**Produces:**
- `PERMISSIONS: dict[str, set[str]]`, `has_permission(user, perm)`.
- `require_permission(perm)`: needs a session row with `is_admin_session` → 403 `admin_session_required`; a missing permission → 403 `forbidden`. Applies the per-admin rate limit.
- `encrypt_secret` / `decrypt_secret` (Fernet key from HKDF(SECRET_KEY)); `new_secret()`, `provisioning_uri(email, secret)`, `verify_code(secret, code)`.
- Routes:
  - `POST /api/admin/auth/login {email, password}` → `{mfa: "setup", secret, uri}` or `{mfa: "required"}`, plus an HttpOnly cookie `jo_admin_step` holding a 5-minute single-use token stored hashed in Redis. Non-admins and wrong passwords get the same 401.
  - `POST /api/admin/auth/mfa/setup {code}` and `POST /api/admin/auth/mfa {code}` → a session cookie with an admin session.
- The Phase 2 routes in `admin.py`:
  - agent, sources, runs, records → `agent.control`;
  - AI → `ai.view`;
  - reports → `overview.view`;
  - company verification → `companies.manage`.

- [ ] Tests:
  - the public-login admin gets 403 on a sample of every admin router, generated from `app.routes`;
  - TOTP setup → verify → session is admin;
  - a wrong code: 5 attempts then 429;
  - the step token can't be reused or used after 5 minutes;
  - a non-admin and a wrong password give an identical response;
  - an `admin` gets 403 on agent routes and a `super_admin` gets 200;
  - the secret is stored encrypted (the DB value doesn't contain the base32 secret);
  - `reset-mfa` clears it.
- [ ] Update existing admin tests to sign in through the admin flow (helper `admin_login(client, db, role)`).
- [ ] RED → implement → GREEN (`tests/test_admin_auth.py tests/test_admin_api.py`) → commit `feat: admin sign-in with TOTP and role permissions`.

### Task 3: Employer jobs and moderation

**Files:**
- `backend/app/services/employer_jobs.py`, `backend/app/api/employer_jobs.py`, `backend/app/schemas/employer_jobs.py`
- `backend/app/services/company.py` (the rename cascade)
- `backend/workers/tasks.py` (`expire_employer_jobs_task`, daily), `celery_app.py`
- tests: `backend/tests/test_employer_jobs.py`

**Produces:**
- `submit_job(db, user, data, job=None, fetch=safe_fetch) -> Job`, which applies the Global Constraints rules.
- `set_company_status(db, company, status)`: leaving `verified` → live employer jobs become `needs_review`; entering `verified` → `needs_review(employer_unverified)` jobs re-run their checks.
- Routes: `GET/POST /api/employer/jobs`, `GET/PUT /api/employer/jobs/{id}`, `POST /api/employer/jobs/{id}/close`.
- `JobIn` fields: title, description, location_text, country, city, workplace_type, employment_type, experience_min/max, salary_min/max/currency/period, application_url, category, `expires_in_days 7..90`.

- [ ] Tests:
  - verified → active, with skills tagged;
  - pending company → needs_review;
  - rejected company → 403;
  - unreachable URL → draft with its reason;
  - duplicate in the company → draft;
  - apply URL already listed by another company → draft duplicate;
  - short description → 422;
  - editing re-runs the checks;
  - close → closed;
  - another company's job → 404;
  - a discovered job is not editable (404);
  - renaming a verified company → pending, and its live jobs go to needs_review;
  - an admin verifying the company republishes them;
  - `expire_employer_jobs_task` expires overdue jobs.
- [ ] RED → implement → GREEN → commit `feat: employer jobs with validation and moderation`.

### Task 4: Recruiter team and invites

**Files:**
- `backend/app/services/team.py`, `backend/app/api/team.py`
- the `recruiter_invite` template in `backend/app/core/email.py` and its strings in the 30 `backend/app/locales/*.json`
- `api/employer.py` (owner-only company edits)
- tests: `backend/tests/test_team.py`

**Produces:**
- `GET /api/employer/team`; `POST /api/employer/team/invites {email}` (owner, at most 20 pending, 7 days); `DELETE /api/employer/team/invites/{id}`.
- `POST /api/employer/team/accept {token}`: email must match, else 403 `invite_email_mismatch`; already in a company → 409 `already_in_company`; adds the employer role and the profile.
- `DELETE /api/employer/team/{user_id}` (owner; never the last owner; drops the role); `POST /api/employer/team/{user_id}/owner`.
- `PUT /employer/profile` company fields and the logo upload are owner-only (403 `owner_only`).

- [ ] Tests:
  - invite email in Mailpit outbox with a token link;
  - accept with a mismatched email → 403;
  - already in a company → 409;
  - expired or revoked → 400;
  - a recruiter can manage jobs but not the company profile;
  - removing the last owner → 409;
  - another company's team → 404;
  - i18n keys present in every locale (extend `test_email_i18n`).
- [ ] RED → implement → GREEN → commit `feat: recruiter team and invites`.

### Task 5: Page-view beacon, employer stats and history

**Files:**
- `backend/app/api/jobs.py` (`POST /jobs/{slug}/view`)
- `backend/app/services/employer_stats.py`, routes in `employer_jobs.py`
- tests: `backend/tests/test_employer_stats.py`

**Produces:**
- The beacon: no auth, CSRF-exempt, open jobs only. Counts once per HMAC(IP) and job every 30 minutes through Redis. Bot user-agents (`bot|crawl|spider|preview`) are ignored. Answers 204.
- `GET /api/employer/stats?days=7|30|90` → `{totals: {views, saves, apply_clicks}, jobs: [...], series: [{day, views, apply_clicks}]}`.
- `GET /api/employer/history` → closed and expired employer jobs with `published_at` and `closed_at` (from `updated_at`).

- [ ] Tests:
  - views count once per 30 minutes per IP;
  - bots are ignored;
  - another company's numbers never appear;
  - the series covers every day in the range, including zeros;
  - the response has no "applicants" key.
- [ ] RED → implement → GREEN → commit `feat: job page views and employer analytics`.

### Task 6: Admin overview and job management

**Files:**
- `backend/app/api/admin_console.py` (jobs, overview), `backend/app/services/admin_jobs.py`
- tests: `backend/tests/test_admin_jobs.py`

**Produces:**
- `GET /api/admin/overview` (spec A).
- `GET /api/admin/jobs` (q, status, origin, company, source_id, from, to, page) and `GET /api/admin/jobs/{id}` (job, source record, processing logs, verification logs, duplicates).
- `PATCH /api/admin/jobs/{id}` (validated fields).
- `POST /api/admin/jobs/{id}/{approve|reject|expire|reverify|delete|restore}`.
  - approve → active (only from needs_review, draft or pending);
  - reject takes `{reason}`;
  - delete saves `status_before_delete` and sets `deleted`;
  - restore puts it back.
- All audited.

- [ ] Tests:
  - overview counts match seeded data;
  - job page views come from our own counter (`job_page_views_30d`, 0 when nothing was counted);
  - deleted jobs are hidden from `/api/jobs`, detail (404), alerts and recommendations, and restore brings them back;
  - approve sets `published_at`;
  - every action writes an audit row;
  - `admin` role allowed; non-admin 403.
- [ ] RED → implement → GREEN → commit `feat: admin overview and job management`.

### Task 7: Admin users and companies

**Files:**
- `backend/app/api/admin_console.py` (users, companies), `backend/app/services/admin_users.py`
- tests: `backend/tests/test_admin_users.py`

**Produces:**
- Users:
  - `GET /api/admin/users` (q, role, status, page) and `GET /api/admin/users/{id}` (audited view, with audit history);
  - `POST …/{suspend|reactivate|verify-email|delete}` (reason required for suspend and delete);
  - `POST …/{grant-admin|revoke-admin|reset-mfa}` (`admins.manage`; never on super_admins or yourself).
- Companies: `GET/POST /api/admin/companies` and `GET/PATCH /api/admin/companies/{id}` (status changes go through `set_company_status`; the detail includes vacancies and sources).

- [ ] Tests:
  - suspend revokes sessions and blocks login;
  - you can't act on yourself;
  - you can't act on a super_admin;
  - `admin` can't grant admin and `super_admin` can;
  - delete uses `delete_account` and is audited with its reason;
  - a company PATCH to rejected sends its jobs to needs_review;
  - viewing a user is audited.
- [ ] RED → implement → GREEN → commit `feat: admin user and company management`.

### Task 8: Admin email, system and audit

**Files:**
- `backend/app/api/admin_console.py` (email, system, audit)
- tests: `backend/tests/test_admin_system.py`

**Produces:**
- `GET /api/admin/email/notifications` (kind, status, email, page).
- `GET /api/admin/email/suppressions` and `DELETE /api/admin/email/suppressions/{id}` (audited).
- `GET/PUT /api/admin/email/users/{id}/preferences` (GET audited).
- `GET /api/admin/email/templates` and `GET /api/admin/email/templates/{kind}?locale=`: rendered HTML and text with sample data; context values are escaped.
- `GET /api/admin/system` (`system.view`): DB, Redis, worker heartbeat, queues, ClamAV ping, SMTP configured, storage bytes for media and resumes, recent errors.
- `GET /api/admin/audit` (actor, action, target, from, to, page).

- [ ] Tests:
  - template previews for every kind and locale give 200;
  - suppression lift is audited;
  - system reports ClamAV "down" when unreachable, not an error;
  - `admin` gets 403 on system and `super_admin` gets 200;
  - audit filters work.
- [ ] RED → implement → GREEN → commit `feat: admin email, system and audit views`.

### Task 9: Frontend — admin sign-in and console shell

**Files:**
- `frontend/src/app/[locale]/admin/login/page.tsx`
- `frontend/src/components/admin/{admin-login,mfa-step}.tsx`
- `frontend/src/lib/guard.ts` (`requireAdminSession` uses `/api/admin/me`; add that route in Task 2 if missing)
- admin layout and nav, filtered by the permissions from `/api/admin/me`
- tests: `frontend/tests/admin-auth.test.tsx`

**Produces:**
- Sign-in steps: email+password, then a TOTP setup step (QR from `uri` via a small QR SVG encoder, plus the text key), then a code step.
- The nav shows only permitted sections; links are hidden but the server still enforces.

- [ ] Tests: the step flow with a mocked API; a wrong code shows its message; the setup step shows the key; the nav hides super-admin sections for `admin`.
- [ ] RED → implement → GREEN (`npx vitest run`) → commit `feat: admin sign-in pages and console shell`.

### Task 10: Frontend — admin overview and jobs

**Files:**
- `frontend/src/app/[locale]/admin/page.tsx` (overview)
- `frontend/src/app/[locale]/admin/jobs/page.tsx` and `jobs/[id]/page.tsx`
- `frontend/src/components/admin/{job-table,job-actions,stat-card,spark}.tsx`
- tests: `frontend/tests/admin-jobs.test.tsx`

- [ ] Tests: the actions call the right endpoints; reject requires a reason; delete confirms first; the history list renders the processing logs.
- [ ] RED → implement → GREEN → commit `feat: admin overview and job pages`.

### Task 11: Frontend — admin users, companies, email, system and audit

**Files:**
- `frontend/src/app/[locale]/admin/{users,users/[id],companies,companies/[id],email,system,audit}/page.tsx`
- components to match
- tests: `frontend/tests/admin-manage.test.tsx`

- [ ] Tests: suspend and delete require a reason; your own row shows no actions; the template preview loads a locale; the system cards show down states.
- [ ] RED → implement → GREEN → commit `feat: admin users, companies, email and system pages`.

### Task 12: Frontend — employer jobs, analytics and team

**Files:**
- `frontend/src/app/[locale]/employer/{jobs,jobs/new,jobs/[id],analytics,team}/page.tsx`
- `frontend/src/app/[locale]/team/accept/page.tsx`
- `frontend/src/components/employer/*`
- the beacon on `jobs/[slug]` (`navigator.sendBeacon`)
- the dashboard with real figures
- `messages/*.json` (30 locales)
- tests: `frontend/tests/employer.test.tsx`

- [ ] Tests:
  - the job form validates its fields and maps each server `review_reason` to its message;
  - closing confirms first;
  - analytics show views, saves and Apply clicks and never the word "applicants";
  - the team page offers invite and remove only to owners;
  - accepting shows the mismatch message;
  - i18n completeness passes.
- [ ] RED → implement → GREEN → commit `feat: employer jobs, analytics and team pages`.

### Task 13: E2E, docs and live check

**Files:**
- `frontend/e2e/employer.spec.ts`
- `frontend/e2e/admin.spec.ts` (sign in via TOTP: a helper computes codes from `E2E_ADMIN_TOTP` with node crypto)
- `backend/app/cli.py` fixtures
- `docs/*.md`

- [ ] E2E tests:
  - **Employer:** employer registers → company pending → posts a job → it shows "Waiting for review" → admin approves the company → the job is live in search → the employer sees a view count after visiting the page → invites a recruiter → the recruiter accepts and edits the job.
  - **Admin:** sign in with TOTP → suspend a user → the user can't sign in → reactivate → delete a job → it's gone from search → restore.
  - **Security:** an admin signed in through the public login is sent to `/admin/login`.
- [ ] Run the full backend, frontend and Playwright suites, `next build`, and migrations up/down/up.
- [ ] Update ARCHITECTURE, DATABASE_SCHEMA, API_DOCUMENTATION, SECURITY, DEPLOYMENT, ENVIRONMENT_VARIABLES, IMPLEMENTATION_STATUS and PROJECT_PLAN.
- [ ] Commit `test: phase 4 e2e; docs`.
