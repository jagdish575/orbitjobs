# Architecture

## Overview

```
Browser ──► Next.js (frontend, :3000) ──/api/* rewrite──► FastAPI (backend, :8000) ──► PostgreSQL 18
                 │  server components fetch                     │                     └► Redis 7
                 └──── BACKEND_INTERNAL_URL ───────────────────►│                        (rate limits, cache;
                                                                 └► SMTP (Mailpit in dev)  Celery broker in Phase 2)
```

- One server, Docker Compose (decided). Services: `postgres`, `redis`, `mailpit` (dev only),
  `backend`, `frontend`. The `app` profile adds the two application containers.
- The browser only ever talks to its own origin. `/api/*` is rewritten to FastAPI, so the session
  cookie is first-party and CORS is not needed for the site itself.
- Server components call the backend directly over the internal network and forward the user's
  cookies (`src/lib/server-api.ts`).

## Repository layout

| Path | Purpose |
|---|---|
| `backend/app/core` | config, database, Redis, security primitives, CSRF, rate limiter, email, locales, validation helpers |
| `backend/app/models` | SQLAlchemy models (see DATABASE_SCHEMA.md) |
| `backend/app/schemas` | Pydantic request/response models |
| `backend/app/services` | business logic: auth, profiles, companies, job search, uploads, audit |
| `backend/app/api` | thin FastAPI routers |
| `backend/app/cli.py` | operator commands: `create-admin`, `e2e-fixtures` |
| `backend/alembic` | migrations |
| `backend/ai_engine`, `agents`, `workers` | empty packages reserved for Phase 2 |
| `frontend/src/app/[locale]` | all routes, locale-prefixed |
| `frontend/src/components` | UI, layout, jobs, forms, profile, home |
| `frontend/src/lib` | API clients, schemas, formatters, filters, guards |
| `frontend/messages/<locale>.json` | UI strings, 30 locales |
| `frontend/src/content` | career articles and legal texts (English) |
| `frontend/e2e`, `frontend/tests` | Playwright and Vitest suites |

## Key decisions and trade-offs

- **Opaque server sessions over JWTs.** Sessions are random 32-byte tokens stored hashed in
  `user_sessions`; revocation (logout, password reset, account deletion) is immediate.
  Cost: one indexed lookup per authenticated request.
- **Double-submit CSRF.** Every state-changing request must echo the `jo_csrf` cookie in
  `X-CSRF-Token`. Works with SameSite=Lax cookies and plain fetch.
- **PostgreSQL search first.** `tsvector` with the language-neutral `simple` configuration plus
  `pg_trgm` word similarity and a literal substring fallback. Handles every script we support
  (tested with Arabic, Hindi, Chinese, emoji). OpenSearch is deferred until volume needs it.
- **Next.js 16 without Cache Components.** Pages read live data and cookies per request; the
  classic rendering model keeps next-intl simple. Revisit in Phase 5 performance work.
- **Translations as files, per locale.** `messages/<locale>.json` is the source of truth. A test
  enforces identical key sets, preserved placeholders and rich-text tags, and that each locale is
  actually translated (<15% identical to English).
- **Apply is a plain link** to `/api/jobs/{slug}/apply`, which records the click (IP stored only
  as an HMAC) and answers 302 to the stored original URL. Only `http`/`https` URLs on currently
  open jobs are ever redirected to.
- **Employer data before admin tooling.** Employers create a company in `pending` state; only an
  administrator (Phase 4) can verify it. Employers cannot set verification fields (422).

## Phase 2 shape (planned, not built)

Celery beat schedules discovery per source; each source adapter fetches through one SSRF-safe
HTTP client; raw records are stored before extraction, so EURI outages only delay AI steps.
Deterministic extraction runs first; EURI (OpenAI-compatible, `https://api.euron.one/api/v1/euri`)
fills gaps under a daily token budget. Dedup: canonical URL → content hash → trigram →
embeddings, with same-company identity required to merge.
