# Environment variables

Copy `.env.example` to `.env`. Never commit `.env`.

## Backend

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `ENV` | yes | `development` | `development`, `test`, `staging` or `production`. Outside development/test cookies are Secure, HSTS is sent and `/api/docs` is hidden in production. |
| `SECRET_KEY` | yes | – | ≥32 chars. Used for HMAC of click IPs. Generate with `python -c "import secrets;print(secrets.token_hex(32))"`. |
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
| `EURI_API_KEY` | Phase 2 | empty | key from euron.one/euri. Empty = AI steps disabled, nothing faked. |
| `EURI_BASE_URL` | Phase 2 | `https://api.euron.one/api/v1/euri` | per docs.euri.ai |
| `EURI_MODEL` | Phase 2 | `gpt-4o-mini` | any model id from `GET /models` |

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
`E2E_BASE_URL`, `MAILPIT_URL`, `E2E_REDIS_DB`.
