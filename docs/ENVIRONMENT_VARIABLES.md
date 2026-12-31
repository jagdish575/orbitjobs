# Environment variables

Copy `.env.example` to `.env`. Never commit `.env`.

## Backend

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `ENV` | yes | `development` | `development`, `test`, `staging` or `production`. Outside development/test cookies are Secure, HSTS is sent and `/api/docs` is hidden in production. |
| `SECRET_KEY` | yes | – | ≥32 chars. HMAC of click and page-view IPs, and the key that encrypts admin authenticator secrets: changing it invalidates every admin's authenticator (run `reset-mfa`). Generate with `python -c "import secrets;print(secrets.token_hex(32))"`. |
| `DATABASE_URL` | yes | – | `postgresql+psycopg://user:pass@host:5432/db` |
| `REDIS_URL` | yes | `redis://localhost:6381/0` | rate limits and caching |
| `FRONTEND_ORIGIN` | yes | `http://localhost:3000` | used in email links and CORS |
| `SMTP_HOST`, `SMTP_PORT` | yes | `localhost`, `1026` | Mailpit in development; your provider in production |
| `SMTP_USER`, `SMTP_PASSWORD` | prod | empty | provider credentials |
| `SMTP_USE_TLS` | prod | `false` | STARTTLS |
| `SMTP_FROM` | yes | `JobOrbit AI <no-reply@joborbit.local>` | sender; must be a verified domain at your provider |
| `CONTACT_INBOX` | no | empty | where contact-form messages are emailed; stored in the DB either way |
| `FORWARDED_ALLOW_IPS` | prod | `127.0.0.1` | read by uvicorn: proxies whose `X-Forwarded-For` is trusted. Compose sets the private network `172.28.0.0/24`. Never `*`. |
| `MEDIA_ROOT` | yes | `./media` | uploaded images (Docker volume `media` at `/data/media`) |
| `EURI_API_KEY` | no | empty | key from euron.one/euri. Empty = AI steps disabled, nothing faked; rules still classify. Shown to admins only as "set"/"not set". |
| `EURI_BASE_URL` | no | `https://api.euron.one/api/v1/euri` | per docs.euri.ai |
| `EURI_MODEL` | no | `gpt-4o-mini` | chat model; any id from `GET /models` |
| `EURI_EMBED_MODEL` | no | `text-embedding-3-small` | embeddings for the last dedup layer |
| `EURI_TIMEOUT_S` | no | `30` | per request |
| `EURI_MAX_RETRIES` | no | `3` | attempts per call, with backoff after 429, 5xx, timeouts and network errors; 401 (bad key) and 403 (quota, then paused until the next UTC day) are not retried |
| `RESUME_ROOT` | yes | `./private/resumes` | private resume files (Docker volume `resumes` at `/data/resumes`); never served by `/api/media` |
| `CLAMAV_HOST`, `CLAMAV_PORT` | prod | empty, `3310` | clamd for upload scanning; Compose sets `clamav`. Empty with scanning required → uploads answer 503 |
| `RESUME_SCAN_REQUIRED` | no | `true` | `false` is accepted only with `ENV=development` or `test`; such resumes are marked "not scanned" |
| `EMAIL_PROVIDER` | no | `smtp` | the only value today. Provider bounce webhooks are not built; permanent SMTP rejections are tracked |
| `EMAIL_UNSUBSCRIBE_BASE` | no | empty | base URL for unsubscribe links; empty uses `FRONTEND_ORIGIN` |
| `EURI_PRICE_IN_PER_1K`, `EURI_PRICE_OUT_PER_1K` | no | `0` | USD per 1,000 tokens, for the cost column in `ai_usage`; 0 for free-tier models |

The daily token budget is not an environment variable: admins set it in the console
(`ai_daily_token_budget`, default 8,000 of the free tier's 10,000). Resume extraction has its own
share, `ai_resume_daily_tokens` (default 2,000), which discovery cannot spend.

## Frontend

| Variable | Default | Purpose |
|---|---|---|
| `BACKEND_INTERNAL_URL` | `http://localhost:8000` | where Next.js proxies `/api/*` and where server components fetch |
| `NEXT_PUBLIC_SITE_URL` | `http://localhost:3000` | absolute URLs in metadata |
| `NEXT_PUBLIC_ALLOW_INDEXING` | unset | set to `true` only in production to allow search engines; otherwise every page is `noindex` |

## Compose

`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` (defaults `joborbit` / `joborbit_dev` /
`joborbit`). Change the password before any shared or production deployment.

## Tests

`TEST_DATABASE_URL` (default `…/joborbit_test`), `TEST_REDIS_URL` (default Redis DB 15),
`E2E_BASE_URL`, `MAILPIT_URL`, `E2E_REDIS_DB`, `E2E_ADMIN_TOTP` (test-only authenticator key of the
fixture admin; defaults to the one in `app/cli.py`). The backend test suite blanks `EURI_API_KEY`
so tests never call the real AI API.
