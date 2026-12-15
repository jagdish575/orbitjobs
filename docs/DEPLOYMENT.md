# Deployment

Target: one Linux server running Docker Compose. Nginx (or Caddy) in front terminates HTTPS.

## Local development

```
cp .env.example .env                       # then set SECRET_KEY
docker compose up -d postgres redis mailpit
cd backend && uv sync && uv run alembic upgrade head
uv run python -m app.cli create-admin --email you@example.com
uv run uvicorn app.main:app --reload --port 8000
cd ../frontend && npm ci && npm run dev    # http://localhost:3000
```
Mailpit's inbox is at http://localhost:8026. Host ports: Postgres 5434, Redis 6381, SMTP 1026.

## Tests

```
docker compose exec -T postgres psql -U joborbit -c "CREATE DATABASE joborbit_test"   # once
cd backend && uv run pytest            # 121 tests
cd frontend && npm test && npm run lint # 149 unit tests
```

### Running end-to-end tests

```
docker compose exec -T postgres psql -U joborbit -c "CREATE DATABASE joborbit_e2e"    # once
cd backend
export ENV=test DATABASE_URL=postgresql+psycopg://joborbit:joborbit_dev@localhost:5434/joborbit_e2e REDIS_URL=redis://localhost:6381/2
uv run alembic upgrade head && uv run python -m app.cli e2e-fixtures
uv run uvicorn app.main:app --port 8000 &
cd ../frontend && npm run dev &
npx playwright test                    # 43 tests at 1440, 768 and 375 px, uses system Chrome
```
Fixture data is labelled "(test data)" and never loads unless `ENV=test`.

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
7. Reverse proxy: use `infrastructure/nginx.conf`. It forwards `/` to the frontend (which proxies
   `/api/*` to the backend) and **overwrites** `X-Forwarded-For` with the real client address.
   The backend trusts that header only from the private compose network (`FORWARDED_ALLOW_IPS`).
   Never expose ports 3000 or 8000 publicly, or clients could forge their IP.

Both images build and the backend container's health check passes (verified 2026-12-15).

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
