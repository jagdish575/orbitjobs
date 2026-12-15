# JobOrbit AI — Design

Date: 2026-12-15 · Status: approved direction (single server, Docker), Phase 1 next

## Intent

A real global job discovery platform, intended for public launch and later monetised
through AdSense, sponsored listings and employer plans. The core value is a discovery
engine that finds ~50 new, verified, unique jobs a day from permitted sources and always
sends candidates to the employer's original application page. Everything shown is backed
by the database: no sample jobs, no fake counters, no pretend integrations.

## Goals

- Five phases, each shippable and tested before the next starts (see the master brief).
- Honest empty states: with zero jobs the site says so and shows real zeros.
- Discovery that respects source terms, rate limits and robots; never bypasses access controls.
- An AI layer that is optional at runtime: when EURI is down or out of quota, raw records are
  kept and AI steps are queued for retry.
- 30 UI locales, English default, RTL for Arabic and Urdu.

## Non-goals (initial release)

- Payments of any kind (data model only, behind a flag).
- Live AdSense (components exist, disabled).
- Automated social posting (drafts + approval workflow only).
- Scraping HTML from sites whose terms forbid it.

## Anti-goals (fails even if it "works")

- Invented jobs, recycled vacancies or fabricated application URLs.
- An LLM that can write SQL, change permissions or delete records.
- Machine translations presented as professional translations.
- Two genuinely different roles merged as duplicates.

## Constraints found

- **EURI** (Euron's gateway, official docs at docs.euri.ai): OpenAI-compatible.
  Base `https://api.euron.one/api/v1/euri`, `POST /chat/completions`, `POST /embeddings`,
  `GET /models`, header `Authorization: Bearer <key>`. Response carries
  `usage.prompt_tokens / completion_tokens`. Errors: 400, 401, 403 (daily quota or wallet),
  429, 500. Free tier is 10,000 tokens/day; Plus is 100,000. Therefore extraction is
  deterministic first (structured ATS fields, regex, HTML-to-text), and the LLM fills only
  missing or ambiguous fields, with a per-day token budget the admin can set.
- Host: one server running Docker Compose (user's choice). Local dev uses the same compose.
- Local machine: Docker 29, uv, Node 26, Python 3.14 (backend pins 3.13 for ML wheel safety).
  Postgres 18 and Redis 7 images present.
- Repo: `orbitjobs/` is its own git repo (it sat inside the parent websites repo).

## Approaches considered

1. **Single server, Docker Compose: Next.js + FastAPI + Postgres + Redis + Celery (chosen).**
   Cheapest, workers fit naturally, one place to monitor. Trade-off: the user owns server upkeep
   and backups; vertical scaling only until split.
2. Vercel frontend + managed backend/DB/Redis. Less upkeep, higher monthly cost, more moving
   parts and cross-origin auth. Rejected by the user.
3. Next.js full-stack (no Python). Fewer services, but the brief mandates Python for AI/NLP and
   Celery; rejected.

## Architecture (decided)

```
frontend/        Next.js (App Router, TS, Tailwind, Framer Motion, TanStack Query, RHF+Zod, next-intl)
backend/         FastAPI app: api/ (routers), core/ (config, security, db), models/, schemas/, services/
backend/ai_engine/   provider interface + EURI provider, extraction, classification, matching, dedup
backend/agents/      discovery, extraction, classification, dedup, verification, publishing, monitoring
backend/workers/     Celery app, beat schedule, tasks (thin wrappers that call agents/services)
infrastructure/      docker-compose, nginx, Dockerfiles, backup scripts
tests/e2e/           Playwright; backend unit/integration tests live in backend/tests
docs/                the eight required documents + specs/plans
```

`ai_engine`, `agents` and `workers` are Python packages inside the backend project so they
share models and config without a second dependency tree; they are separate modules with
no imports from `api/`.

- **Auth:** FastAPI issues opaque session tokens stored hashed in `user_sessions`, sent as an
  HttpOnly, Secure, SameSite=Lax cookie. CSRF: double-submit token on state-changing requests.
  Passwords: Argon2id. Email verification and reset tokens: single-use, hashed, expiring.
  Login rate limited per IP and per account (Redis). Admin sessions shorter, separate login route,
  MFA-ready (TOTP columns present).
- **Roles:** `user_roles` rows (candidate, employer, admin, super_admin); permission checks are
  backend dependencies. The frontend hides nothing for security.
- **Frontend ↔ backend:** browser calls same-origin `/api/*`, which nginx (prod) or the Next.js
  rewrite (dev) proxies to FastAPI, so cookies stay first-party. Server components fetch the
  backend directly over the internal network for SEO pages.
- **Search:** Postgres full-text (`tsvector` + GIN) and `pg_trgm` for fuzzy matching. OpenSearch
  is deferred until volume justifies it (documented trade-off).
- **i18n:** next-intl, locale-prefixed routes (`/en/...`, `/ar/...`), `dir="rtl"` for ar/ur,
  preference saved on the user and in a cookie. Each locale file has a `_meta.status`
  (`source`, `machine`, `reviewed`); non-English starts as `machine` and the UI footer says so.
  Job descriptions are never auto-translated; any translation is labelled as such.
- **Discovery sources (Phase 2):** adapters for public board APIs that employers publish for
  embedding (Greenhouse Job Board API, Lever Postings API, Ashby Posting API) and public
  feeds with attribution terms (Remotive, Arbeitnow). Each source row stores its terms URL,
  attribution requirement, rate limit and an enabled flag; all ship disabled until an admin
  enables them after reading the terms.
- **Outbound fetching:** one SSRF-safe HTTP client (scheme allowlist, DNS resolve and block
  private/loopback/link-local/metadata ranges, re-check every redirect, size and time limits).
- **Dedup:** URL canonicalisation → content hash → trigram fuzzy (title/company/location) →
  embedding cosine (local sentence-transformers, EURI embeddings as optional provider).
  Same company identity required to merge; ambiguous pairs go to `needs_review`.
- **Apply Now:** `/api/jobs/{slug}/apply` records the click then 302s to the stored original URL;
  the button label names the destination domain.

## Phase 1 scope (next)

Repo scaffold, compose (postgres, redis, backend, frontend), migrations for the Phase 1 tables
(each later phase adds its own migration; no empty tables ahead of their code), auth (register,
verify, login/logout, forgot/reset, delete account), onboarding role choice, candidate profile
with completion %, employer registration + company, job search and job detail with Apply
redirect, companies and categories pages, homepage with real stats, i18n with 30 locales,
legal/about/contact pages, tests (pytest + Playwright), and the eight required documents.
Email in Phase 1 uses an SMTP provider via env; in dev, Mailpit in compose catches mail so
flows are testable for real.

## Left to the builder

Component styling details, exact copy, index tuning, test fixtures, internal module names.
