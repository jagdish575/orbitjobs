# Deployment

Target: one Linux server running Docker Compose. Nginx (or Caddy) in front terminates HTTPS.

## Local development

```
cp .env.example .env                       # then set SECRET_KEY
docker compose up -d postgres redis mailpit clamav   # clamav: ~1–1.5 GB RAM, first start downloads signatures
cd backend && uv sync && uv run alembic upgrade head
uv run python -m app.cli create-admin --email you@example.com
uv run python -m app.cli seed-sources             # starter job boards, all disabled
uv run uvicorn app.main:app --reload --port 8000
uv run celery -A workers.celery_app worker --loglevel=info --concurrency=2   # discovery worker (as in compose)
uv run celery -A workers.celery_app beat --loglevel=info                     # schedule
cd ../frontend && npm ci && npm run dev    # http://localhost:3000
```
Mailpit's inbox is at http://localhost:8026. Host ports: Postgres 5434, Redis 6381, SMTP 1026.

## Tests

```
docker compose exec -T postgres psql -U joborbit -c "CREATE DATABASE joborbit_test"   # once
cd backend && uv run pytest            # 594 tests (one needs CLAMD_TEST_HOST=127.0.0.1:3310 to test real clamd)
cd frontend && npm test && npm run lint # 182 unit tests
```

### Running end-to-end tests

```
docker compose exec -T postgres psql -U joborbit -c "CREATE DATABASE joborbit_e2e"    # once
cd backend
export ENV=test DATABASE_URL=postgresql+psycopg://joborbit:joborbit_dev@localhost:5434/joborbit_e2e REDIS_URL=redis://localhost:6381/2
uv run alembic upgrade head && uv run python -m app.cli e2e-fixtures
uv run uvicorn app.main:app --port 8000 &
cd ../frontend && npm run dev &
npx playwright test                    # 53 tests at 1440, 768 and 375 px, uses system Chrome
```
Fixture data is labelled "(test data)" and never loads unless `ENV=test`. The fixture admin gets
a test-only authenticator key (`E2E_ADMIN_TOTP` in `app/cli.py`); the tests compute its codes.
The employer journey fetches `https://example.com/?e2e=…` to check its apply link, so it needs
internet access.

## Administrators

```
cd backend
uv run python -m app.cli create-admin --email you@example.com   # super admin; asks for a password
uv run python -m app.cli reset-mfa --email you@example.com      # lost authenticator; signs them out
```
Sign in at `/<locale>/admin/login`. The first sign-in shows a QR code for an authenticator app.
Moderators (`admin` role) are granted from the console by a super admin. Employer jobs expire
through the daily `expire_employer_jobs_task` (02:30 UTC), so Celery beat must run.

## Production (single server)

1. Server: Ubuntu LTS, Docker Engine + Compose plugin, a firewall allowing only 22/80/443.
2. Copy the repository and create `.env` with production values (ENVIRONMENT_VARIABLES.md):
   `ENV=production`, strong `SECRET_KEY` and `POSTGRES_PASSWORD`, real SMTP,
   `FRONTEND_ORIGIN=https://your-domain`, `NEXT_PUBLIC_SITE_URL=https://your-domain`,
   `NEXT_PUBLIC_ALLOW_INDEXING=true` only when you are ready to be indexed.
3. Remove `mailpit` from the production compose (or don't start it) and remove host port bindings
   for Postgres and Redis.
4. `docker compose --profile app up -d --build`
5. `docker compose exec backend /app/.venv/bin/alembic upgrade head`
6. `docker compose exec backend /app/.venv/bin/python -m app.cli create-admin --email …`
   and `… -m app.cli seed-sources` to load the starter job boards (disabled).
7. Reverse proxy: use `infrastructure/nginx.conf`. It forwards `/` to the frontend (which proxies
   `/api/*` to the backend) and **overwrites** `X-Forwarded-For` with the real client address.
   The backend trusts that header only from the private compose network (`FORWARDED_ALLOW_IPS`).
   Never expose ports 3000 or 8000 publicly, or clients could forge their IP.

Both images build and the backend container's health check passes (verified 2026-12-15).

## Turning on job discovery

1. Sign in as an admin and open **Admin → Sources**. Every source starts switched off.
2. For each board, open its terms link and decide whether you accept them. Switch on the ones
   you accept. RemoteOK sources cannot be switched on yet: their terms require an attribution
   link on every listing, which job pages do not show.
3. Open **Admin → Discovery agent**: set the daily target (default 50; it is a ceiling, not a
   promise), the discovery and verification intervals and the AI token budget. The agent starts
   in the running state, so the next 15-minute tick runs every enabled source; **Run discovery now**
   starts one immediately.
4. The `worker` and `beat` containers (app profile) do the work. Check **Admin → Runs** after
   the first run, and `check-sources` if a board reports errors.
5. AI is optional. Without `EURI_API_KEY` the rules still classify jobs and the last dedup layer
   is skipped; **Admin → AI** shows the state.

Stopping: **Pause** and **Stop** both end the current run at the next record and run nothing new
until you resume or start again; manual runs are refused meanwhile. `docker compose stop worker` waits up to 60 s for the current record to finish.

## Resumes and email

- **Scanning.** The `clamav` service must be healthy before resumes can be uploaded; until then
  the resume page explains that uploads are paused. Give the server at least 1.5 GB of free RAM
  for it. The e2e backend can run with `CLAMAV_HOST=127.0.0.1` (real scanning) or, in test only,
  `RESUME_SCAN_REQUIRED=false`.
- **Email.** Everything goes through the SMTP settings. The worker sends queued mail every minute
  and beat runs alerts, digests and reminders (see ARCHITECTURE.md). Use a provider with
  DKIM/SPF set up for your domain. **Bounce and complaint webhooks are not built yet** (user
  decision, 2026-12-16): only permanent SMTP rejections at send time suppress an address.
- **Defaults.** Digests and reminders are off for every account until the user turns them on, so
  enabling the worker sends nothing new to existing users.

## Rollback

- Application: redeploy the previous image tag (`docker compose up -d` with the old tag).
- Database: `alembic downgrade <revision>`; every migration has a tested downgrade. Take a backup
  before any migration in production.

## Backups (to configure before launch)

Nightly `pg_dump -Fc` of the database and a copy of the `media` volume to off-site object
storage, keeping 7 daily and 4 weekly copies, with a monthly restore test. Not yet automated:
scheduled for Phase 5 (see IMPLEMENTATION_STATUS.md).

## Health

`GET /api/health` returns 200 with database and Redis status, 503 when either is down.
The backend image has a Docker `HEALTHCHECK` on it.
