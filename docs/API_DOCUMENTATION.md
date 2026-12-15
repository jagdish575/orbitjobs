# API

Base path `/api`. JSON in and out. Interactive docs at `/api/docs` outside production.

## Conventions

- **Session**: HttpOnly cookie `jo_session` (14 days; admins 8 hours).
- **CSRF**: call `GET /api/auth/csrf` once; send the `jo_csrf` cookie value as `X-CSRF-Token`
  on every POST/PUT/PATCH/DELETE. Missing or mismatched → `403 {"code":"csrf"}`.
- **Errors**: `{"detail": {"code": "...", "message": "..."}}`; validation errors use FastAPI's
  `{"detail": [{"loc": [...], "msg": "..."}]}` with status 422.
- **Rate limits** (per IP unless noted): register 10/h, login 20/15 min plus 5 failures/15 min per
  email (→ 429 `too_many_attempts`), forgot-password 10/h per IP and 3/h per email (silently),
  reset 10/h, resend verification 3/h per user, newsletter 5/h, contact 3/h.

## Endpoints

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/health` | – | `{status, database, redis}`; 503 when degraded |
| GET | `/auth/csrf` | – | sets `jo_csrf`, returns `{csrf_token}` |
| POST | `/auth/register` | – | `{email, password, full_name, role: candidate\|employer, locale}` → 201 `{status:"verification_sent"}`; identical response if the email exists |
| POST | `/auth/verify-email` | – | `{token}` → 200 or 400 `invalid_token` |
| POST | `/auth/login` | – | `{email, password}` → sets session; 401 generic, 403 suspended, 429 locked |
| POST | `/auth/logout` | – | revokes the session, 204 |
| POST | `/auth/forgot-password` | – | `{email}` → always 202 |
| POST | `/auth/reset-password` | – | `{token, password}` → 200; revokes every session |
| POST | `/auth/resend-verification` | session | 202 |
| GET | `/me` | session | `{id, email, full_name, roles, email_verified, preferred_locale, onboarding_complete}` |
| PATCH | `/me` | session | `{full_name?, preferred_locale?}` |
| DELETE | `/me` | session | `{password}` → 204; anonymises and signs out everywhere |
| POST | `/me/roles` | verified | `{role: candidate\|employer}`; admin roles only via CLI |
| GET / PUT | `/candidate/profile` | candidate, verified | PUT changes only fields present in the body; returns `completion_percent` |
| POST | `/candidate/profile/photo` | candidate | multipart `file`; PNG/JPEG/WebP by content, ≤2 MB, re-encoded to WebP ≤512 px |
| GET / PUT | `/employer/profile` | employer, verified | creates the company as `pending`; unknown fields → 422 |
| POST | `/employer/company/logo` | employer | as photo upload |
| GET | `/media/{key}` | – | `<32 hex>.webp` only |
| GET | `/jobs` | – | query: `q, location, country, company, skill, workplace, employment, exp_min, exp_max, salary_min + salary_currency, posted_within (1/7/30), category, sort (relevance/newest/salary), page (≤500), page_size (≤50)` |
| GET | `/jobs/{slug}` | – | job detail; `application_domain` is null when there is no safe URL or the job isn't open |
| GET | `/jobs/{slug}/apply` | – | records an outbound click, 302 to the original URL; 404 if none |
| GET | `/companies` | – | `q, page, page_size` |
| GET | `/companies/{slug}` | – | company with its open jobs |
| GET | `/categories` | – | taxonomy with open-job counts |
| GET | `/stats` | – | `{active_jobs, companies, countries, jobs_added_7d}`, cached 60 s |
| POST | `/newsletter` | – | `{email, locale}` → 202, double opt-in email |
| POST | `/newsletter/confirm` | – | `{token}` |
| POST | `/contact` | – | `{name, email, subject, message≤5000, website (honeypot)}` → 202 |

## CLI

```
python -m app.cli create-admin --email you@example.com --name "Your Name"   # prompts for password
ENV=test python -m app.cli e2e-fixtures                                     # refuses unless ENV=test
```
