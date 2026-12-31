# Implementation status

Last updated: 2027-01-01 · Branch `phase-4-employer-admin` (on `phase-3-candidate` → `phase-2-discovery` → `phase-1-foundation`; none merged)

## Verification run for Phase 4

| Suite | Result |
|---|---|
| Backend pytest | **669 passed, 1 skipped** (the skipped test needs a real clamd) |
| Frontend Vitest | **227 passed** (30-locale completeness includes the 111 new employer strings) |
| Playwright e2e | **53 passed** at 1440, 768 and 375 px: admin sign-in with an authenticator code, public-login admin sent to `/admin/login` (and 403 from the API), suspend → can't sign in → reactivate, delete a job → gone from search → restore; employer registers → posts a job → "In review" → admin verifies the company → live in search → a visit shows as 1 page view → invites a recruiter → recruiter accepts and edits → owner closes it; no sideways overflow on a phone with long titles |
| ESLint / ruff / tsc | clean |
| `next build` | succeeds, all admin and employer routes |
| Migrations | 0001 → 0006 → down to 0005 → 0006 on a scratch database |
| Final review | pending (whole-branch review next) |

## Phase 4 — Employer and admin: done (final review pending)

- [x] Employer jobs: post, edit, close, with the same checks as discovered jobs (apply link opens, no duplicate in the company or anywhere, description ≥120 characters, skills tagged); verified companies go live, others wait for review, failed checks are drafts with the reason; expiry 7–90 days with a daily task
- [x] Company verification follows changes: a rename or new website sends the company and its live jobs back to review; verifying republishes them
- [x] Hiring team: owners invite recruiters by email (30 locales, 7 days, single use), make owners, remove members, never the last owner; recruiters manage all company jobs
- [x] Employer analytics: page views (our own counter, no personal data), saves, Apply clicks for 7/30/90 days, per job and per day; hiring history; no "applicants" figure
- [x] Admin sign-in separate from the public login: password, then TOTP (set up on first sign-in), 8 h admin sessions, replay and brute-force limits; `reset-mfa` CLI
- [x] Role permissions on the server: `admin` (overview, jobs, companies, users, email, audit) and `super_admin` (plus agent, AI, system, admins); every admin route checks them
- [x] Admin console: overview, jobs (filters, detail with history, edit, approve, reject with reason, expire, re-check, soft delete and restore), users (suspend, reactivate, verify email, delete, admin rights), companies (create, edit, status), email (log, blocked addresses, per-person settings, previews of every template in every language), system health, audit log
- [x] Audit of every admin change and of views of one person's details; 300 requests a minute per admin

### Known limits in Phase 4

- No abuse-report feature: the user page shows the account's audit history instead.
- Company status changed from the company edit form sends no email; the verify/reject action does.
- Deleting one's own account as a company's last owner leaves the company without an owner (an
  admin deletion hands ownership on).
- Admin pages, like the employer pages before this phase's fix, log a harmless 401 when a
  signed-out visitor is redirected.
- Translations of the employer pages and the invite email are machine-made, like the rest.

## Verification run for Phase 3

| Suite | Result |
|---|---|
| Backend pytest | **593 passed, 1 skipped** (the skipped test needs a real clamd; it passes with `CLAMD_TEST_HOST=127.0.0.1:3310`, EICAR detected, clean file passed) |
| Frontend Vitest | **182 passed** (30-locale completeness includes all new strings) |
| Playwright e2e | **49 passed** at 1440, 768 and 375 px, with real ClamAV: resume upload → review → profile, match panel, save, apply → track, alert from a search → email in Mailpit → one-click unsubscribe |
| ESLint / ruff / tsc | clean |
| `next build` | succeeds, all candidate routes and `/email/unsubscribe` |
| Migrations | 0005 upgrade → downgrade → upgrade in the test suite |
| Live AI | one resume extraction with the real EURI key: summary, experience, education and years filled by AI, 591 tokens, 8 s; `ai_usage` holds counts only |
| Live skills check | the curated list on 552 real jobs: 7.2 skills per job after company boilerplate is removed (12 before, inflated by footers) |
| Manual browser checks | resume review (en), job page match panel, search with match badges and save buttons, recommended jobs in Arabic (RTL) |
| Final review | independent whole-branch review: 2 critical and 5 important findings plus 4 re-graded minors fixed with regression tests (sender re-sending after one bad email, parser slowdown on long unbroken text, PDF scripts hidden in object streams, email records kept after account deletion, reminder never retried, scan order, parsed details outliving the wipe, scores from minor factors, prompt delimiter, alert URL parameters) |

## Phase 3 — Candidate intelligence: done

- [x] Resume upload (PDF, DOCX) with content checks, ClamAV scanning (fails closed), private storage, owner download, 5 per user
- [x] Rule-based parsing (contact, links, sections in about 10 languages, experience, education, certifications, projects, skills)
- [x] Opt-in AI help with its own token budget; fields marked as AI suggestions
- [x] "Review your extracted information before saving." — every field editable, add or replace per list, nothing saved without approval
- [x] Explainable matching (6 weighted factors, no score without data), match panel and badges, recommended jobs
- [x] Saved jobs, recently viewed, application tracking, profile projects
- [x] Job alerts (instant/daily/weekly/off) created from any search
- [x] Email engine: queue, delivery log, retries, suppression on permanent rejection, opt-in digests and reminders, caps, one-click unsubscribe, welcome and company-verification emails, all 13 emails in 30 locales
- [x] Privacy policy section on resumes and AI help

### Known limits in Phase 3

- **Bounces and complaints:** provider webhooks are not built (email is configuration only by
  decision). Permanent SMTP rejections are tracked; bounces reported later by a provider are not.
- Transactional emails still send inside the request and log failures only to the application
  log, not to `email_delivery_logs`.
- Parsing is rule-based; unusual layouts need the opt-in AI or manual editing. Degrees are not
  scored in matching.
- The free AI tier allows only a few AI-assisted resumes a day (2,000-token share).
- Translations of new pages and emails are machine-made, like the rest of the UI.

## Verification run for Phase 2

| Suite | Result |
|---|---|
| Backend pytest | **356 passed** (Phase 1 plus fetcher and SSRF, adapters, normalisation, classification, AI provider, dedup, verification, pipeline, workers, report, admin API, starter sources, CLI) |
| Frontend Vitest | **158 passed** (adds the admin console components) |
| Playwright e2e | **47 passed** (adds 4 admin console tests) |
| ESLint / ruff / tsc | clean |
| `next build` | succeeds, admin routes included |
| Live source check | 170 public boards probed on 2026-12-16; 91 kept (60 Greenhouse, 7 Lever, 24 Ashby), 12,503 open jobs |
| Live discovery run | 5 boards enabled on a scratch database: 555 postings found, 500 processed in the first batch, 3 duplicates (all identical reposts, checked by hand), 50 published (the daily target), 552 jobs with 552 distinct slugs. A second run found nothing new and published nothing. |
| AI | not exercised live: the configured EURI key has been revoked by EURI (see below). The rules classified 727 of 731 live jobs without AI. |

## Verification run for Phase 1

| Suite | Result |
|---|---|
| Backend pytest | **121 passed** (review regressions, auth, roles, profiles, uploads, employer, jobs search and filters, apply redirect, public endpoints, migrations, security primitives, CLI) |
| Frontend Vitest | **149 passed** (30-locale completeness, placeholders and rich-text tags, components, schemas, filters, open-redirect guard) |
| Playwright e2e | **43 passed** at 1440, 768 and 375 px against the live stack with fixtures |
| ESLint / ruff | clean |
| `next build` | succeeds |
| Docker images | backend and frontend build; backend container health check returns 200 |
| Migrations | upgrade → downgrade → upgrade verified in tests |
| Final review | independent whole-branch review; 1 critical and 6 important findings fixed with regression tests (see below) |
| Manual browser checks | homepage (en, ar mobile), registration → email → verification → sign in → onboarding, employer dashboard, candidate profile save, job search, job detail, RTL detail page |

## Phase 1 — Foundation and website: done

- [x] Docker Compose stack (Postgres 18, Redis 7, Mailpit, backend, frontend)
- [x] Schema and migrations for Phase 1 tables, category taxonomy seed
- [x] Registration with role choice, email verification, sign in/out, forgot/reset password, account deletion
- [x] Secure sessions, CSRF, rate limits, lockout without account enumeration, audit log
- [x] Onboarding ("What brings you to JobOrbit AI?"), adding the second role
- [x] Candidate profile builder with every field from the brief and completion percentage
- [x] Employer registration, company profile (pending verification), logo upload
- [x] Job search with keyword, location, country, company, skill, workplace, employment, experience, salary, date, category, sort and pagination
- [x] Job detail with every field from the brief; Apply goes to the original URL with click tracking
- [x] Companies, company detail, categories, remote jobs, career resources (3 original articles), about, contact, privacy, terms, cookies
- [x] Homepage sections, all backed by real API data with honest empty states
- [x] 30 locales, language switcher in navbar and settings, preference stored on the account, RTL for Arabic and Urdu, locale-aware dates, numbers and currency
- [x] Eight project documents

### Known limits in Phase 1

- No jobs exist outside test databases until Phase 2 adds discovery. The live homepage says so.
- Translations are machine-made and labelled; native-speaker review is needed. Career articles and legal texts are English-only by design.
- Legal pages contain an explicit placeholder for the operator's legal name, address and jurisdiction. Counsel should review them before launch.
- Email subjects are English in all locales; localized email bodies come with the Phase 3 email engine.
- Newsletter unsubscribe links arrive with the Phase 3 email engine.
- A layout guard sends signed-out users to `/login?next=/<role>/dashboard` rather than the exact deep link.

## Phase 2 — Discovery agents: done

- [x] Source adapters for Greenhouse, Lever and Ashby public job-board APIs (RemoteOK adapter
      built but blocked until listings can show its required attribution)
- [x] 91 live-checked starter boards, loaded disabled with `seed-sources`; `check-sources` reports counts
- [x] SSRF-safe fetcher with per-host pacing (1 s)
- [x] Raw records stored before processing; per-record savepoints; 3 attempts before `failed`
- [x] Validation, normalisation (location, country, workplace, employment, salary, experience) and rule-based category and seniority
- [x] EURI provider: gap-filling only, schema-validated output, daily token budget, quota and bad-key handling, usage and cost records, embeddings
- [x] Four-layer dedup (URL, hash, same title + location + similar text, embeddings), same company required
- [x] Apply-link verification before publishing; re-verification of open jobs; expiry when a link is gone twice or the job leaves its feed
- [x] Daily publish target (default 50, UTC day), newest first, never padded
- [x] Celery worker and beat in Compose; one run at a time; pause, stop and cancel at record boundaries
- [x] Admin API and English-only admin console: agent state and settings, sources, runs, records, AI status, daily report

### Known limits in Phase 2

- Only three ATS families are covered, so the starter list leans towards technology employers.
- A first run on many boards processes 500 records per batch; the rest follow on the next tick.
- Dedup is strict on titles: a repost with a reworded title is caught only if its URL or text is identical.
- Company records created by discovery are `unverified` and have no website until an admin adds one.
- Job pages do not show source attribution, so sources that require it (RemoteOK) cannot run.

## Acceptance criteria (brief §16)

| Criterion | Status |
|---|---|
| Candidate registration works | ✅ Phase 1 (e2e) |
| Employer registration works | ✅ Phase 1 (e2e) |
| User roles are enforced | ✅ Phase 1 (backend dependencies + tests) |
| Candidate profile is editable | ✅ Phase 1 (e2e) |
| Resume upload and parsing work | ✅ Phase 3 (e2e with real ClamAV) |
| English and language switching work | ✅ Phase 1 (e2e incl. RTL) |
| Job search works | ✅ Phase 1 (e2e) |
| Company pages work | ✅ Phase 1 |
| Original application redirects work | ✅ Phase 1 (e2e checks the 302 target) |
| Discovery agents run on a schedule | ✅ Phase 2 (Celery beat; live run) |
| Daily collection target configurable, default 50 | ✅ Phase 2 (admin settings; tests; live run stopped at 50) |
| Duplicate detection works | ✅ Phase 2 (tests with real false-positive pairs; live run checked by hand) |
| Job verification works | ✅ Phase 2 (before publishing and on a schedule) |
| Jobs are not published without required validation | ✅ Phase 2 (validation, dedup and a live apply-link check before `active`) |
| Agent failures are recoverable | ✅ Phase 2 (savepoints, retries, retry-failed and reprocess, stale lock expiry) |
| Admin can start, stop and pause agents | ✅ Phase 2 (API, console, e2e) |
| Admin can manage sources and jobs | ◐ Sources in Phase 2; job moderation Phase 4 |
| Admin can manage users and companies | ⏳ Phase 4 (admin accounts exist via CLI) |
| AI API monitoring works | ✅ Phase 2 (`/admin/ai`, usage table; live state shows the revoked key as `auth_failed`) |
| AI matching works | ✅ Phase 3 (explainable rule-based score; AI used for resume extraction) |
| Email notifications work | ✅ Phase 3 (alerts, digests, reminders, welcome, company verification; e2e through Mailpit); bounce webhooks deferred |
| Employer dashboard works | ◐ Company status and editing done; job posting and analytics Phase 4 |
| Subscription architecture exists, billing disabled | ⏳ Phase 5 |
| AdSense placements ready but disabled | ⏳ Phase 5 |
| Website is responsive | ✅ e2e overflow checks at 375/768/1440 |
| Security tests pass | ✅ Phases 1–3 (auth, SSRF, upload checks, malware scan, token scoping, prompt-injection delimiters) |
| Performance is tested | ⏳ Phase 5 (Lighthouse budgets) |
| Deployment documentation is complete | ◐ Single-server guide written; CI/CD Phase 5 |
| Database backups are configured | ⏳ Phase 5 |

## Blocked on credentials or decisions

- **EURI API key**: a new key was set on 2026-12-16 and verified (chat and embeddings answer 200).
- **Email provider** for production (SMTP credentials) and, later, its bounce webhook.
- **ClamAV** needs about 1.5 GB of RAM on the server.
- **Operator legal details** for the privacy policy and terms.
- **Source approval**: all 91 starter boards ship disabled. Someone has to read each board's
  terms and switch on the accepted ones in Admin → Sources.

## Final review fixes (2026-12-15)

- Client IP could be spoofed with `X-Forwarded-For` (uvicorn trusted every proxy): now only the
  private app network is trusted, and nginx overwrites the header (`infrastructure/nginx.conf`).
  Registration also has a per-email limit of 3 per hour.
- NUL characters in queries or JSON caused 500s: rejected with 422 before validation.
- Registration timing revealed existing accounts: the password is hashed on every path.
- Login lockout raced under parallel requests and turned off when Redis was down: attempts are
  counted atomically before the password check, and sign-in returns 503 if Redis is unreachable.
- Lockout expiry differed between real and unknown emails: one counter now drives both.
- Very large images could exhaust memory: 16-megapixel cap checked from the header, decoding
  warnings treated as errors, images shrunk before conversion.
- Deleting an account left the profile photo downloadable: the file is now removed.
- An invalid currency code would have crashed job pages: formatting now falls back to no salary.

### Deferred minor findings

- Concurrent duplicate submissions (same company name, double-submitted employer profile, new
  skills, newsletter, same-email registration) can hit unique constraints and return 500.
- Search joins `companies` twice and loads description/search_vector for list cards.
- CSRF cookie not `__Host-` prefixed and no Origin check (SameSite=Lax limits impact).
- No request-size cap in the app itself (nginx caps bodies at 3 MB).
- `getMe()` is called more than once per page; wrap in React `cache()`.
- Pages beyond the last page show an empty list rather than a range message; companies page allows page numbers above the API cap.
- `e2e-fixtures` checks only `ENV`, not the database name.
- Newsletter confirmation tokens don't expire; reset passwords aren't checked against the email name; no Content-Security-Policy yet; Apply clicks aren't rate-limited.
