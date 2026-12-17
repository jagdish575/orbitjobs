# Phase 4 — Employer dashboard and admin control centre: design

Date: 2026-12-17 · Branch `phase-4-employer-admin` (from `phase-3-candidate`, unmerged) · Brief §8

## Intent

Employers manage their own listings and see how they perform. Administrators get full,
audited control of the platform from one console. Every number shown comes from the database,
and anything we cannot measure says "not configured" or is left out. We never invent figures or
claim applications we cannot see.

## Goals

- **Employer jobs.** Create, edit and close jobs, all through the same validation as discovered
  jobs. The job shows its status and the reason it is waiting or was rejected.
- **Employer analytics.** Per job and in total: page views, saves, Apply clicks (30 days), and a
  hiring history of closed and expired jobs.
- **Recruiters.** Company owners invite recruiters by email, see the team and remove members.
- **Admin console** with sections A–H of the brief: overview, jobs, agent (exists), AI
  monitoring (exists), users, companies, email, system.
- **Admin security.**
  - A separate admin sign-in with TOTP MFA enrolled on first sign-in.
  - 8-hour sessions (exist).
  - Two roles, checked on the server for every route.
  - Every action audited and rate-limited.
  - CSRF on every write (exists).

## Non-goals

- Applications through JobOrbit. "Applicant interest" means saves, views and Apply clicks, and
  it is labelled that way.
- Editing email templates in the browser. Templates are previewed per locale; their text stays
  in the locale files so the 30 translations stay consistent.
- Provider bounce webhooks (user decision, Phase 3).
- Third-party analytics. Pageviews are our own counter.
- Billing, AdSense, SEO, CI (Phase 5).

## Anti-goals

- A "candidates applied" count.
- An admin action without an audit row.
- An admin page that relies on hiding buttons for security.
- An employer seeing or changing another company's data.
- Disabling MFA for an admin without a super admin and an audit trail.

## Decisions

### Employer job moderation (user: "your pick")

Every employer job gets the automated checks:
- the same required fields as discovery;
- an apply URL that passes `safe_external_url` and answers when fetched (`verify_apply_url`);
- a description of at least 120 characters;
- no duplicate in the same company (`find_duplicate`);
- skill tagging (`tag_job`).

What happens next depends on the company:
- **Verified company:** the job becomes `active` when the checks pass.
- **Unverified or pending company:** the job becomes `needs_review` with
  `review_reason = "employer_unverified"` and waits for an admin.
- **A check fails:** the employer sees the reason (field errors 422, or a job saved as `draft`
  with `review_reason = "apply_url_unreachable"` / `"duplicate"`). They fix it and resubmit.

Editing an active job re-runs the checks. Closing sets `closed`; closed jobs stay visible on
the detail page with the existing notice.

### Roles

- **`admin`** (moderation): jobs, companies, users (not admins), email logs, reports, overview.
- **`super_admin`** (everything): admin, plus the agent, AI, sources, system, settings, and
  managing admins (grant/revoke admin, reset MFA).
- The existing Phase 2 agent routes move from admin to **super_admin**. The brief says "only
  authorized administrators can control the discovery agent or change global platform settings".
- One permission map in code (`app/core/permissions.py`), e.g. `jobs.moderate`, `agent.control`
  and `admins.manage` mapped to roles. Every admin route depends on `require_permission("…")`.

### Admin sign-in and MFA

- `/admin/login` (frontend) posts to `POST /api/admin/auth/login`, which takes email and password.
- It accepts only users with an admin role; everyone else gets the same generic error as a wrong
  password. It never reveals that the account exists.
- **No TOTP enrolled yet:** the answer is `{mfa: "setup", secret_uri}`, shown as a QR code plus
  the text key. The admin confirms with a code at `POST /admin/auth/mfa/setup`.
- **Enrolled:** `{mfa: "required"}`, then `POST /admin/auth/mfa {code}`.
- Only after the code checks out is an admin session created (`is_admin_session=true`, 8 h).
- The pending step is held in a short-lived (5 min), single-use, server-side token in a cookie.
- TOTP uses `pyotp` (RFC 6238, 30 s, ±1 step). The secret is stored encrypted with a key derived
  from SECRET_KEY (Fernet). Codes are rate-limited to 5 per 10 minutes per account, and
  lockouts are audited.
- **Admin API routes need an admin session.** An ordinary session of an admin user (from the
  public login) gets 403 `admin_session_required`. The public login keeps working for an admin's
  candidate or employer roles.
- **Recovery:** a super admin can reset another admin's MFA (audited). The CLI `create-admin`
  can also reset it. There are no recovery codes this phase.

### Pageviews

- A new table `job_page_views (job_id, day, views)` is incremented by a beacon:
  `POST /api/jobs/{slug}/view`, no auth, CSRF-exempt, rate-limited per IP and job to 1 per 30
  minutes using a Redis key on an HMAC of the IP.
- No personal data is stored. Bots are skipped by a user-agent check.
- The admin overview's "pageviews" is the sum of this table, labelled "job page views (our
  counter)".

## Design

### Employer

- **Backend:** `app/api/employer_jobs.py`, `services/employer_jobs.py`.
  - `GET /employer/jobs` (company's jobs, all statuses) and `POST /employer/jobs`.
  - `GET/PUT /employer/jobs/{id}`, `POST /employer/jobs/{id}/close`.
  - `GET /employer/stats?days=30` (per job and totals: views, saves, Apply clicks; daily
    series).
  - `GET /employer/history` (closed and expired jobs with their open dates).
- **Ownership:** a job belongs to a company through `Job.company_id`. It is editable only by
  that company's employers and only if it was created by an employer (`jobs.origin =
  employer|discovery`, new column). Discovered jobs are read-only to employers.
- **Recruiters.** `EmployerProfile` gains `is_owner` (the creator is the owner, and existing
  rows backfill to owner).
  - `GET /employer/team`; `POST /employer/team/invites {email}` (owner only, at most 20 pending
    invites).
  - The invite email carries a single-use token valid 7 days. Accepting it while signed in as
    a verified user adds the employer role and links them to the company.
  - `DELETE /employer/team/{user_id}` (owner only; never the last owner).
  - Invites can be revoked. Transactional email kind `recruiter_invite`, in 30 locales.
- **Frontend:**
  - `/employer/jobs` (list with status badges and reasons);
  - `/employer/jobs/new` and `/employer/jobs/[id]` (form; closing confirms first);
  - `/employer/analytics` (per-job table and a 30-day line of views and clicks);
  - `/employer/team`;
  - the dashboard gets real figures.
  - All 30 locales.

### Admin console (English, as in Phase 2)

| Section | Backend | Frontend |
|---|---|---|
| A. Overview | `GET /admin/overview`: users by role and status, companies by verification, jobs by status, duplicates, pending review, job page views (30 d), Apply clicks (30 d), email sent/failed/suppressed (7 d), discovery today | `/admin` cards and two small series |
| B. Jobs | `GET /admin/jobs` (q, status, origin, company, source, date, paging), `GET /admin/jobs/{id}` (incl. source record, processing logs, verification logs, duplicates), `PATCH` (edit fields, validated like employer edits), `POST …/approve`, `/reject {reason}`, `/expire`, `/reverify`, `/delete` (soft: `status=deleted`, hidden everywhere) and `/restore` (back to the status before deletion) | `/admin/jobs`, `/admin/jobs/[id]` |
| C. Agent | exists; moved to super_admin; queue status (Redis queue lengths) added | exists |
| D. AI | exists; moved to super_admin | exists |
| E. Users | `GET /admin/users` (q, role, status), `GET /admin/users/{id}`, `POST …/suspend {reason}` (revokes sessions), `/reactivate`, `/verify-email`, `/delete {reason}` (existing `delete_account`); admins only via super_admin (`/grant-admin`, `/revoke-admin`, `/reset-mfa`); never on yourself | `/admin/users`, `/admin/users/[id]` |
| F. Companies | `GET/POST /admin/companies`, `GET/PATCH /admin/companies/{id}` (edit, status), verification (exists), vacancies and linked sources in the detail | `/admin/companies`, `/admin/companies/[id]` |
| G. Email | `GET /admin/email/notifications` (kind, status, email search), `GET /admin/email/suppressions` + `DELETE` (lift, audited), `GET /admin/email/users/{id}/preferences` and `PUT`, `GET /admin/email/templates` and `/templates/{kind}?locale=` (rendered preview with sample data) | `/admin/email` with tabs |
| H. System | `GET /admin/system` (super_admin): DB (ping, size, table counts), Redis (ping, memory), worker heartbeat, queue lengths, ClamAV ping, SMTP configured, storage usage of media and resumes, recent error logs (`AgentLog` level error and failed emails), audit log `GET /admin/audit` (actor, action, target, dates) | `/admin/system`, `/admin/audit` |

**"Reports" in user management:** there is no reporting feature yet. The section shows users'
audit history; abuse reports are out of scope (noted as a limit).

### Data (migration 0006)

- `jobs.origin` (`discovery` default, `employer`), `jobs.created_by` (FK users, null), and
  `jobs.status_before_delete`. New job status `deleted` and job statuses `draft` and `closed`
  (closed exists).
- `employer_profiles.is_owner`.
- `recruiter_invites` (`id, company_id, email citext, token_hash UNIQUE, invited_by,
  expires_at, accepted_at, revoked_at`).
- `job_page_views` (`job_id, day`, PK both, `views int`).
- `users.mfa_secret` exists and holds the encrypted secret; add `users.mfa_enabled_at`.

## Left to the builder

- Page layouts within the existing design system and the admin console's look.
- The exact columns of each table.
- The chart component, reusing the existing simple SVG approach or a small dependency.
- Rate-limit numbers not stated here (keep them in line with Phase 1).

## Builder-check answers (builder's calls, under the user's "your pick")

1. **Employer and discovered companies stay separate.** There is no claiming or merging this
   phase; it is a later admin feature.
   - Employer jobs are deduplicated within their company (`find_duplicate`).
   - They are also checked against **every** job's canonical apply URL. If the link is already
     listed anywhere, the job is saved as `draft` with `review_reason="duplicate"`.
   - Employer analytics cover the company's employer-origin jobs.
2. **Invites.**
   - The signed-in user's email must match the invite (case-insensitive). Otherwise the answer
     is 403 `invite_email_mismatch`.
   - A user already linked to a company gets 409 `already_in_company`.
   - On accept, `recruiter_name` is the user's full name and `company_email` is the invite
     address.
   - Removal deletes the employer profile and the employer role. Jobs they created stay with
     the company (`created_by` kept).
3. **Owners** edit the company profile and logo, manage the team, and can make another member
   an owner (`POST /employer/team/{user_id}/owner`). A company can have several owners and
   always keeps at least one. **Recruiters** create, edit and close any of the company's jobs.
4. **Company status.**
   - A `rejected` company cannot post (403 `company_rejected`).
   - When a company leaves `verified` (admin change), or a verified company's owner changes its
     name or website, the company goes back to `pending`. Its live employer jobs go to
     `needs_review` (`employer_unverified`) until it is verified again, which republishes those
     that still pass their checks.
5. **No manual drafts.** `draft` only marks a job that failed a check. Every save runs the full
   checks, and the employer fixes the job and saves again.
6. **Super admins.**
   - The console's `grant-admin` / `revoke-admin` act only on the `admin` role.
   - Super admins are created only with the CLI.
   - A super admin cannot revoke or reset another super admin from the console. The CLI resets
     MFA for anyone.
   - Nobody can act on their own account.
7. **Audit** covers every change and every view of one person's details (user detail and that
   user's email preferences). Lists and searches are not audited. All admin routes are
   rate-limited per admin to 300 a minute.
8. **Employer jobs expire.** `jobs.expires_at` defaults to 60 days after publishing (the form
   allows 7–90). A daily task marks them `expired`, and they appear in the hiring history.
9. **Admin sessions.**
   - `/admin/login` sets the same `jo_session` cookie, holding an admin session
     (`is_admin_session=true`, 8 h). That session can also use candidate and employer routes.
   - A session from the public login is never an admin session, so admin APIs answer it with
     403 `admin_session_required`, and the admin layout redirects to `/admin/login`.
   - E2E fixtures give the fixture admin a test-only TOTP secret, so Playwright computes codes.
