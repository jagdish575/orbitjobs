# Phase 1 — Foundation and Website Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A running JobOrbit AI with real auth, onboarding, candidate and employer profiles, 30-locale UI, and job search/detail with original-URL Apply, all backed by Postgres.

**Architecture:** Docker Compose runs postgres, redis, mailpit, backend (FastAPI) and frontend (Next.js). The browser only talks to same-origin `/api/*`, proxied to FastAPI so session cookies stay first-party. Server components read the backend over the internal network.

**Tech Stack:** Python 3.13, FastAPI 0.168, SQLAlchemy 2.1, Alembic 1.20, Pydantic 2.14, psycopg 3.3, argon2-cffi 25, redis-py 8, pytest 9 · Next.js 16.5, React 19.3, next-intl 4.17, Tailwind 4.3, motion 15, TanStack Query 5, react-hook-form 7.93, zod 4.6, lucide-react, Vitest 5, Playwright 1.66 · Postgres 18, Redis 7, Mailpit.

**Spec:** `docs/superpowers/specs/2026-12-15-joborbit-ai-design.md` and the master brief (sections 5, 10, 11, 13, 14).

## Global Constraints

- No sample, seed or placeholder jobs/companies in any non-test database. Empty states say "No jobs yet" and stats show real zeros.
- Never fabricate an application URL; Apply only redirects to a stored `http`/`https` `application_url`.
- No secret in code; every setting comes from env via `backend/app/core/config.py` (`Settings`).
- Passwords: Argon2id. Session, verification and reset tokens: 32 random bytes, stored only as SHA-256 hashes.
- Session cookie `jo_session`: HttpOnly, SameSite=Lax, Secure when `ENV != "development"`; candidate/employer TTL 14 days, admin 8 hours.
- CSRF: cookie `jo_csrf` (readable) must equal header `X-CSRF-Token` on POST/PUT/PATCH/DELETE.
- Locales (exact codes): `en hi es fr de pt ar zh-CN zh-TW ja ko it nl ru tr id vi th bn ur mr ta te gu pa pl sv da nb uk`. Default `en`. RTL: `ar ur`.
- Non-English locale files carry `"_meta": {"status": "machine"}`; footer shows "Machine-translated — help us improve" for `machine` locales.
- Job descriptions are shown in their original language, never auto-translated.
- Postgres FTS uses the `simple` configuration (language-agnostic) plus `pg_trgm`.
- Motion respects `prefers-reduced-motion`. No Three.js in Phase 1.
- Colour tokens: navy `#0B1530`, ink `#0E1A3A`, electric blue `#2563FF`, violet accent `#7C5CFF`, greys from Tailwind `slate`. Font: Geist Sans and Geist Mono.

## Review Focus

- Search with non-Latin input (Arabic, Hindi, Chinese, emoji) must return results or an empty list, never a 500 — tested in Task 8.
- A job whose `application_url` is missing or uses `javascript:`/`data:` must not render Apply and the redirect endpoint returns 404 — tested in Task 8.
- `Foo@Example.com ` and `foo@example.com` are the same account (trimmed, lower-cased) — tested in Task 4.
- A used or expired reset/verify token is rejected, and resetting a password revokes every existing session — tested in Task 4.
- An empty database renders the homepage, /jobs and /companies without errors, with zero counts — tested in Tasks 8 and 14.

---

## File Structure

```
orbitjobs/
  docker-compose.yml            dev stack
  .env.example                  every variable, documented
  backend/
    pyproject.toml  Dockerfile  alembic.ini
    alembic/versions/0001_phase1.py
    app/main.py                 app factory, middleware, routers
    app/core/{config,db,redis,security,csrf,ratelimit,email,logging}.py
    app/models/{user,profile,company,job,misc}.py
    app/schemas/{auth,profile,company,job,misc}.py
    app/services/{auth,profile,company,job_search,uploads}.py
    app/api/{deps,auth,me,candidate,employer,jobs,companies,public}.py
    ai_engine/ agents/ workers/   empty packages with README (Phase 2)
    tests/conftest.py + test_*.py
  frontend/
    package.json  next.config.ts  Dockerfile
    src/i18n/{routing,request}.ts  messages/<locale>.json
    src/app/[locale]/...           routes from brief §13 (public, auth, candidate, employer)
    src/components/...             ui/, layout/, jobs/, forms/
    src/lib/{api,server-api,format}.ts
    tests/ (vitest)  e2e/ (playwright)
  docs/  PROJECT_PLAN.md ARCHITECTURE.md DATABASE_SCHEMA.md API_DOCUMENTATION.md
         SECURITY.md DEPLOYMENT.md ENVIRONMENT_VARIABLES.md IMPLEMENTATION_STATUS.md
```

Phase 1 migration creates the Phase 1 tables only; later phases add their own migrations (no empty tables shipped ahead of their code).

---

### Task 1: Stack skeleton and health check

**Files:** Create `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/pyproject.toml`, `backend/Dockerfile`, `backend/app/main.py`, `backend/app/core/{config,db,redis,logging}.py`, `backend/{ai_engine,agents,workers}/__init__.py`, `backend/tests/conftest.py`, `backend/tests/test_health.py`

**Interfaces:**
- Produces: `Settings` (pydantic-settings, env prefix none) with `ENV, DATABASE_URL, REDIS_URL, SECRET_KEY, FRONTEND_ORIGIN, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, CONTACT_INBOX, MEDIA_ROOT, EURI_API_KEY, EURI_BASE_URL, EURI_MODEL`; `get_settings() -> Settings` (lru_cached); `engine`, `SessionLocal`, `get_db() -> Iterator[Session]`; `get_redis() -> redis.Redis`; `create_app() -> FastAPI`.
- Test fixtures: `db` (transaction rolled back per test on database `joborbit_test`), `client` (TestClient with `get_db` overridden), `redis_client` (db 15, flushed per test).

- [ ] **Step 1:** Write `test_health_reports_dependencies`: `GET /api/health` → 200, JSON `{"status":"ok","database":"ok","redis":"ok"}`; and `test_health_degraded_when_redis_down` (override `get_redis` with a client on port 1) → 503, `"redis":"error"`.
- [ ] **Step 2:** Compose: `postgres:18` (volume, healthcheck `pg_isready`), `redis:7-alpine`, `axllent/mailpit` (1025/8025), backend (uvicorn, port 8000), frontend (port 3000). `docker compose up -d postgres redis mailpit`; create `joborbit_test` DB.
- [ ] **Step 3:** Run `cd backend && uv run pytest tests/test_health.py -v` → FAIL (no app).
- [ ] **Step 4:** Implement config, db, redis, JSON logging (never logs `Authorization`, cookies, passwords), `create_app()` with `/api/health`, CORS limited to `FRONTEND_ORIGIN`, security headers middleware (`X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`).
- [ ] **Step 5:** Run tests → PASS. Commit `feat: backend skeleton and health check`.

### Task 2: Phase 1 schema and migration

**Files:** Create `backend/app/models/*.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_phase1.py`, `backend/tests/test_migrations.py`, `backend/tests/test_models.py`

**Interfaces:**
- Produces SQLAlchemy models: `User(id uuid, email citext unique, password_hash, full_name, preferred_locale default 'en', email_verified_at, status enum active|suspended|deleted, failed_login_count, locked_until, created_at, updated_at, deleted_at)`, `UserRole(user_id, role enum candidate|employer|admin|super_admin, unique(user_id, role))`, `UserSession(id, user_id, token_hash unique, csrf_hash, ip, user_agent, created_at, expires_at, revoked_at)`, `AuthToken(id, user_id, purpose enum verify_email|reset_password, token_hash unique, expires_at, used_at)`, `CandidateProfile` (all brief §5.6 fields; experience/education/certifications as JSONB lists validated by schemas; `resume_file_key` nullable), `Skill(id, name, slug unique)`, `CandidateSkill(profile_id, skill_id, pk both)`, `Company(id, name, slug unique, website, industry, country, city, description, logo_key, verification_status enum unverified|pending|verified|rejected, created_by)`, `EmployerProfile(user_id pk, company_id, recruiter_name, company_email, job_title)`, `JobCategory(id, slug unique, name_key)`, `Job(id, slug unique, title, company_id, description, description_lang, location_text, city, country char(2), workplace_type enum onsite|hybrid|remote, employment_type enum full_time|part_time|contract|internship|temporary, experience_min, experience_max, seniority, salary_min, salary_max, salary_currency char(3), salary_period enum year|month|hour, application_url, source_url, canonical_url, content_hash, status enum pending_verification|verified|active|expired|closed|rejected|needs_review, category_id, posted_at, first_discovered_at, last_verified_at, search_vector tsvector generated, created_at, updated_at)`, `JobSkill(job_id, skill_id)`, `OutboundClick(id, job_id, user_id nullable, ip_hash, created_at)`, `NewsletterSubscriber(email unique, locale, confirmed_at, unsubscribed_at)`, `ContactMessage`, `AuditLog(id, actor_id, action, target_type, target_id, metadata jsonb, ip, created_at)`.
- Indexes: GIN on `jobs.search_vector`; trigram GIN on `jobs.title`, `companies.name`; btree on `jobs(status, posted_at desc)`, `jobs.country`, `jobs.company_id`, `jobs.canonical_url` unique where not null, `jobs.content_hash`, `jobs.source_url`.

- [ ] **Step 1:** Write `test_upgrade_then_downgrade_roundtrip` (alembic upgrade head, downgrade base, upgrade head on a scratch DB → no error) and `test_email_unique_case_insensitive` (two users `A@x.io`/`a@x.io` → `IntegrityError`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement models and hand-checked migration (extensions `citext`, `pg_trgm`; `search_vector` = `setweight(to_tsvector('simple', title),'A') || setweight(to_tsvector('simple', coalesce(location_text,'')),'B') || setweight(to_tsvector('simple', coalesce(description,'')),'C')`).
- [ ] **Step 4:** Run → PASS. Commit `feat: phase 1 schema`.

### Task 3: Security primitives

**Files:** Create `backend/app/core/{security,csrf,ratelimit}.py`, `backend/tests/test_security.py`

**Interfaces:**
- Produces: `hash_password(pw: str) -> str`, `verify_password(pw: str, hashed: str) -> bool`, `needs_rehash(hashed: str) -> bool`; `new_token() -> tuple[str, str]` (raw urlsafe, sha256 hex); `hash_token(raw: str) -> str`; `validate_password_strength(pw: str) -> None` raises `ValueError` (min 10 chars, not in a bundled 10k common list, not containing the email local part); `CSRFMiddleware`; `RateLimiter(redis, key: str, limit: int, window_s: int).hit() -> bool` (fixed window, `INCR`+`EXPIRE`).

- [ ] **Step 1:** Tests: hash differs from input and verifies; wrong password fails; `new_token` raw ≠ hash and `hash_token(raw)==hash`; `validate_password_strength("password123")` raises; POST without CSRF header → 403, matching header → passes; limiter allows 5 then blocks 6th within window.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. Commit `feat: security primitives`.

### Task 4: Authentication API and email

**Files:** Create `backend/app/core/email.py`, `backend/app/services/auth.py`, `backend/app/schemas/auth.py`, `backend/app/api/{deps,auth}.py`, `backend/app/templates/email/*.{html,txt}`, `backend/tests/test_auth.py`

**Interfaces:**
- Consumes: Task 3 primitives, Task 2 models.
- Produces endpoints (all JSON, all mutating ones CSRF-checked; `GET /api/auth/csrf` sets `jo_csrf`):
  `POST /api/auth/register {email, password, full_name, role: candidate|employer, locale}` → 201, sends verify email; existing email → 201 with identical body and sends "you already have an account" mail (no enumeration).
  `POST /api/auth/verify-email {token}` → 200 | 400.
  `POST /api/auth/login {email, password}` → 200 sets `jo_session` | 401 generic; 5 failures/15 min per account → `locked_until` +15 min; 20/15 min per IP → 429.
  `POST /api/auth/logout` → 204 revokes session.
  `POST /api/auth/forgot-password {email}` → 202 always.
  `POST /api/auth/reset-password {token, password}` → 200, revokes all sessions.
  `POST /api/auth/resend-verification` (authenticated) → 202, limited 3/hour.
  `DELETE /api/me {password}` → 204: soft-delete, anonymise email to `deleted+<id>@invalid`, null PII profile fields, revoke sessions, audit log.
  `GET /api/me` → `{id, email, full_name, roles[], email_verified, preferred_locale, onboarding_complete}`.
- Deps: `current_user(request, db) -> User` (401), `require_roles(*roles)` → 403, `require_verified` → 403 `{"code":"email_unverified"}`.
- `EmailSender.send(to, template, locale, context)`; SMTP via `smtplib` in a thread; templates have English text plus locale subject line from backend `locales/<code>.json` (falls back to `en`).

- [ ] **Step 1:** Tests: register→mailpit (or captured `FakeEmailSender`) receives verify link; verify then login sets cookie; `Foo@Example.com ` and `foo@example.com` collide; wrong password 401 message identical to unknown email; 6th failed login → locked; reset token works once, second use 400; token older than 60 min (verify: 48 h) → 400; reset revokes old session (old cookie → 401 on `/api/me`); delete account then login → 401.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. Commit `feat: authentication`.

### Task 5: Onboarding and role management

**Files:** Create `backend/app/api/me.py`, `backend/tests/test_onboarding.py`

**Interfaces:**
- Produces: `POST /api/me/roles {role: candidate|employer}` adds a role (never admin roles; those only via CLI `python -m app.cli create-admin`); `PATCH /api/me {full_name?, preferred_locale?}` (locale must be one of the 30 codes).
- `onboarding_complete` = has candidate profile row or employer profile row.

- [ ] **Step 1:** Tests: candidate adds employer role → roles has both; posting `role: admin` → 422; non-admin hitting a `require_roles("admin")` test route → 403; invalid locale → 422; locale persists on `/api/me`.
- [ ] **Step 2–4:** FAIL → implement (plus `app/cli.py create-admin --email`) → PASS. Commit `feat: onboarding roles`.

### Task 6: Candidate profile and completion score

**Files:** Create `backend/app/services/profile.py`, `backend/app/schemas/profile.py`, `backend/app/api/candidate.py`, `backend/app/services/uploads.py`, `backend/tests/test_candidate_profile.py`

**Interfaces:**
- Produces: `GET/PUT /api/candidate/profile` (require candidate + verified), `POST /api/candidate/profile/photo` (multipart). `completion_percent(profile: CandidateProfile) -> int`.
- Weights (sum 100): full_name 5, headline 10, photo 5, phone 5, country+city 10, current_title 5, experience ≥1 entry 15, education ≥1 entry 10, skills ≥3 15, preferred_titles ≥1 5, employment_type+workplace pref 5, linkedin or github or portfolio 5, availability 5.
- `store_image(upload) -> str` key: accept PNG/JPEG/WebP by magic bytes (not filename), max 2 MB, re-encode with Pillow to WebP ≤ 512px, store under `MEDIA_ROOT/<uuid>.webp`; served via `GET /api/media/{key}`.
- URL fields must be `https?://`; LinkedIn must have host `linkedin.com` or `*.linkedin.com`, GitHub `github.com`.

- [ ] **Step 1:** Tests: empty profile → 0; fully filled → 100; skills upserted by slug (`"Python"` and `"python"` one skill); `javascript:alert(1)` portfolio → 422; a `.jpg` upload whose bytes are PHP text → 422; 3 MB image → 413; employer-only user → 403.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `feat: candidate profile`.

### Task 7: Employer profile and company

**Files:** Create `backend/app/services/company.py`, `backend/app/schemas/company.py`, `backend/app/api/employer.py`, `backend/tests/test_employer.py`

**Interfaces:**
- Produces: `GET/PUT /api/employer/profile {company_name, company_email, company_website, industry, country, city, recruiter_name, description}` creates/updates `Company` (slug from name, suffix `-2`… on clash) with `verification_status="pending"` on first save; `POST /api/employer/company/logo` reuses `store_image`. Employers can never set `verification_status` (field ignored; admin flow in Phase 4).
- `company_email` domain must match `company_website` domain or a subdomain for "domain match" flag `email_domain_matches: bool` (shown to admins later; not a gate).

- [ ] **Step 1:** Tests: create sets pending; payload with `verification_status:"verified"` stays pending; slug clash → `acme-2`; candidate-only user → 403; domain match true/false cases.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `feat: employer profile`.

### Task 8: Public jobs, companies, stats, apply, newsletter, contact

**Files:** Create `backend/app/services/job_search.py`, `backend/app/schemas/job.py`, `backend/app/api/{jobs,companies,public}.py`, `backend/tests/test_jobs.py`, `backend/tests/test_public.py`

**Interfaces:**
- Produces:
  `GET /api/jobs?q&location&country&company&skill&workplace&employment&exp_min&exp_max&salary_min&posted_within=1|7|30&category&sort=relevance|newest|salary&page=1&page_size=20(max 50)` → `{items: JobCard[], total, page, page_size}`; only `status in (active, verified)` jobs.
  `JobCard {slug, title, company{name, slug, logo_url}, location_text, country, workplace_type, employment_type, salary{min,max,currency,period}|null, posted_at, skills[]}`.
  `GET /api/jobs/{slug}` → `JobDetail` = card + `description, description_lang, experience_min/max, seniority, source_domain, application_domain|null, first_discovered_at, last_verified_at, status`; expired/closed still returned (page shows status, `noindex`).
  `GET /api/jobs/{slug}/apply` → records `OutboundClick` (ip stored as sha256(ip+SECRET_KEY)) and `302` to `application_url`; 404 if missing or scheme not http/https.
  `GET /api/companies?q&page`, `GET /api/companies/{slug}` (+ its active jobs), `GET /api/categories` (with active job counts), `GET /api/stats` → `{active_jobs, companies, countries, jobs_added_7d}` cached 60 s in Redis.
  `POST /api/newsletter {email, locale}` (double opt-in mail, rate 5/hour/IP), `POST /api/contact {name, email, subject, message≤5000}` (rate 3/hour/IP, stored + emailed to `CONTACT_INBOX`).
- Search: `q` → `websearch_to_tsquery('simple', q)` OR `title % q` (trigram) ranked by `ts_rank` + similarity; `location` ilike on `location_text`/city.

- [ ] **Step 1:** Tests (fixture jobs inserted inside the test transaction only): filters each narrow results; pagination totals; `q="مهندس"`, `q="डेवलपर"`, `q="开发"`, `q="🚀"` → 200; `q` of 500 chars → 422 (max 200); job with `application_url=None` → apply 404 and detail `application_domain: null`; `javascript:` URL → 404; apply records one click; `rejected` job not in search, 404 on detail; empty DB → `/api/stats` all zeros, `/api/jobs` `total: 0`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `feat: public jobs api`.

### Task 9: Frontend foundation, i18n and design system

**Files:** Create `frontend/` (Next 16 app, TS strict), `src/i18n/{routing,request}.ts`, `src/middleware.ts`, `messages/*.json` (30), `src/app/[locale]/layout.tsx`, `src/components/layout/{navbar,footer,language-switcher,mobile-nav}.tsx`, `src/components/ui/{button,input,select,card,badge,skeleton,empty-state}.tsx`, `src/lib/{api,server-api,format}.ts`, `src/app/globals.css`, `tests/i18n.test.ts`, `scripts/check-locales.ts`

**Interfaces:**
- Produces: `apiFetch<T>(path, init?)` (browser; adds `X-CSRF-Token` from cookie, `credentials: "include"`, throws `ApiError{status, code, message}`); `serverApi<T>(path)` (uses `BACKEND_INTERNAL_URL`, forwards cookie); `formatDate(d, locale)`, `formatSalary(s, locale)` via `Intl`; `next.config.ts` rewrites `/api/:path*` → backend.
- Locale switcher writes cookie `NEXT_LOCALE` and, when signed in, `PATCH /api/me {preferred_locale}`.
- `messages/en.json` is the key source; others produced by translating every value (keys identical).

- [ ] **Step 1:** Vitest `i18n.test.ts`: every locale file has exactly the key set of `en.json`; every ICU placeholder in `en` appears in each translation; for each non-English locale fewer than 15% of values equal the English value; `ar`,`ur` are in `rtlLocales`.
- [ ] **Step 2:** Run `npm test` → FAIL. **Step 3:** Implement layout (`<html lang dir>`), tokens, navbar (search, Jobs, Companies, Remote, Resources, language, auth state), footer with machine-translation notice. **Step 4:** PASS + `npm run build` succeeds. Commit `feat: frontend foundation and i18n`.

### Task 10: Homepage

**Files:** Create `src/app/[locale]/page.tsx`, `src/components/home/{hero-search,categories,latest-jobs,remote-jobs,top-companies,stats,how-it-works,ai-promo,resources,newsletter}.tsx`, `src/components/jobs/job-card.tsx`

- Hero search submits to `/{locale}/jobs?q=&location=`; animated orbit motif in SVG + CSS (paused under reduced motion). Sections read `/api/stats`, `/api/jobs?sort=newest&page_size=6`, `/api/jobs?workplace=remote&page_size=6`, `/api/companies?page_size=8`, `/api/categories`; each shows `empty-state` when its list is empty. Stats tiles render the real numbers, including 0. Newsletter form posts to `/api/newsletter` with zod validation.
- [ ] **Step 1:** Vitest: `JobCard` renders salary only when present; `Stats` renders `0` values (not hidden). **Step 2–4:** FAIL → implement → PASS; `npm run build`. Commit `feat: homepage`.

### Task 11: Auth pages and onboarding

**Files:** Create `src/app/[locale]/(auth)/{register,login,forgot-password,reset-password,verify-email,onboarding}/page.tsx`, `src/components/forms/*`, `src/lib/auth.ts`

- Register asks role first ("What brings you to JobOrbit AI?" — A/B cards), then fields; employer path collects company fields and posts `/api/employer/profile` after verification. Forms use react-hook-form + zod mirroring backend rules (backend stays authoritative; server errors mapped to fields). Protected route groups `candidate/*`, `employer/*` check `/api/me` in a server layout and redirect to `/login?next=`.
- [ ] **Step 1:** Vitest: register schema rejects 9-char password and bad email; onboarding shows both role options. **Step 2–4:** FAIL → implement → PASS. Commit `feat: auth pages`.

### Task 12: Candidate and employer areas

**Files:** Create `src/app/[locale]/candidate/{dashboard,profile,settings}/page.tsx`, `src/app/[locale]/employer/{dashboard,company,settings}/page.tsx`, `src/components/profile/*`

- Profile builder with completion ring from API `completion_percent`, repeatable experience/education/certification entries, skills tag input, photo upload. Settings: language, change password (reset flow), delete account (password confirm). Employer dashboard shows company verification status. Routes for Phase 3/4 features (resume, saved, alerts, employer jobs) are not created yet.
- [ ] **Step 1:** Vitest: experience entry add/remove; delete-account dialog requires typed password. **Step 2–4:** FAIL → implement → PASS. Commit `feat: candidate and employer areas`.

### Task 13: Jobs, companies, categories and content pages

**Files:** Create `src/app/[locale]/{jobs,jobs/[slug],companies,companies/[slug],categories,remote-jobs,career-resources,about,contact,privacy-policy,terms,cookies}/page.tsx`, `src/components/jobs/{filters,results,apply-button,job-meta}.tsx`

- Filters sync to URL search params; results are server-rendered; pagination links. Detail shows every field in brief §5.7; "Original description (not translated)" label; Apply is an `<a href="/api/jobs/{slug}/apply" rel="noopener nofollow" target="_blank">` labelled "Apply on {application_domain}" and absent when `application_domain` is null; expired/closed jobs show a status banner and `robots: noindex`. Legal pages contain real policy text describing what this codebase actually collects (account data, cookies `jo_session`/`jo_csrf`/`NEXT_LOCALE`, click logs with hashed IP).
- [ ] **Step 1:** Vitest: `ApplyButton` not rendered for null domain; filters serialise to `?workplace=remote&page=1`. **Step 2–4:** FAIL → implement → PASS. Commit `feat: jobs and content pages`.

### Task 14: End-to-end tests, docs and phase report

**Files:** Create `frontend/playwright.config.ts`, `frontend/e2e/{auth,profile,search,i18n,empty}.spec.ts`, `backend/app/cli.py` command `e2e-fixtures` (refuses unless `ENV=test`), all eight `docs/*.md`.

- [ ] **Step 1:** Playwright (against compose with `ENV=test` DB `joborbit_e2e`): register candidate → open verify link from Mailpit API → login → complete profile to ≥50%; register employer → company pending; search "engineer" → open job → Apply link `href` points at `/api/jobs/<slug>/apply` and a request to it returns 302 to the fixture's URL; switch to `ar` → `<html dir="rtl">` and persists after reload; empty DB → homepage shows "0" stats and empty states. Viewports 375, 768, 1440.
- [ ] **Step 2:** Run `npx playwright test` → fix until PASS. Run `uv run pytest` and `npm test` and `npm run lint` → all PASS.
- [ ] **Step 3:** Write the eight docs; IMPLEMENTATION_STATUS.md lists every brief §16 criterion with done / not started / blocked-on-credentials, and records real test counts from the runs.
- [ ] **Step 4:** Commit `docs: phase 1 documentation and status`.
