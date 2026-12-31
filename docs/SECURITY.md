# Security

## Implemented in Phase 1

| Area | Control | Where |
|---|---|---|
| Passwords | Argon2id (m=19 MiB, t=2, p=1), rehash on login when parameters change; min 10 chars, rejects the 10k most common passwords (also with trailing digits/symbols stripped) and passwords containing the email name | `app/core/security.py` |
| Sessions | random 32-byte tokens, only SHA-256 stored; HttpOnly, SameSite=Lax, Secure outside dev/test; rotated on login; revoked on logout, reset and deletion | `services/auth.py`, `api/auth.py` |
| CSRF | double-submit cookie, constant-time compare, all non-GET routes | `core/csrf.py` |
| Brute force | per-IP limits; a per-email attempt counter incremented atomically before the password check (applies to unknown emails too, so lockout reveals nothing); sign-in fails closed (503) if Redis is down; equal-time hashing on login and registration; 3 registrations per email per hour | `api/auth.py` |
| Enumeration | register and forgot-password give the same response whether or not the account exists; the owner gets an "account exists" email instead | `api/auth.py` |
| Tokens | verify 48 h, reset 60 min, single use; using one invalidates its siblings | `services/auth.py` |
| RBAC | server-side `require_roles`; admin roles cannot be self-assigned (CLI only); employers cannot set verification status | `api/deps.py` |
| Input validation | Pydantic on every body and query; ISO country/currency allow-lists; URL fields http(s) only; LinkedIn/GitHub host checks that reject look-alikes (`linkedin.com.evil.com`) | `schemas/` |
| Uploads | content sniffing (not extension), 2 MB cap, 16-megapixel cap read from the header, decompression warnings treated as errors, shrink before convert, files removed on account deletion, re-encode to WebP (drops metadata and payloads), random names, strict key regex when serving | `services/uploads.py`, `api/media.py` |
| Open redirects | Apply only redirects to `http`/`https` URLs on open jobs; post-login `next` must be a same-site relative path | `services/job_search.py`, `frontend/src/lib/auth.ts` |
| XSS | React escaping; job descriptions rendered as text (never `dangerouslySetInnerHTML`); email templates escape every value | frontend, `core/email.py` |
| SQL injection | SQLAlchemy parameters everywhere; LIKE wildcards escaped | `services/job_search.py` |
| Headers | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on both apps; HSTS from the API outside dev/test | `main.py`, `next.config.ts` |
| Privacy | click IPs stored as HMAC; logs redact keys that look like secrets; account deletion anonymises PII and keeps audit integrity | `models/misc.py`, `core/logging.py` |
| Audit | registration, verification, login, password reset, role grants, company creation, deletion, admin creation | `services/audit.py` |
| Client IP | uvicorn trusts `X-Forwarded-For` only from `FORWARDED_ALLOW_IPS` (the private compose network); the public nginx overwrites the header with the real peer address | `backend/Dockerfile`, `docker-compose.yml`, `infrastructure/nginx.conf` |
| Input | NUL characters in query strings and JSON bodies rejected with 422 | `core/input_guard.py` |
| Bots | contact-form honeypot; rate limits on all public write endpoints | `api/public.py` |

## Implemented in Phase 2

| Area | Control | Where |
|---|---|---|
| SSRF | every outbound fetch (feeds and apply-link checks) resolves the host, refuses private, loopback, link-local, multicast, reserved, CGNAT and metadata addresses, connects to the checked IP (with SNI, so DNS rebinding cannot swap it), follows at most 5 redirects by hand and re-checks each, caps bodies at 10 MB, times out a connect or read after 15 s, ignores proxy environment variables, http(s) only; malformed hosts, redirects and control characters fail that one fetch | `agents/net.py` |
| Source input | admins choose a source kind and an identifier matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$`; the feed URL is built from a fixed template, so no admin-supplied URL is ever fetched | `schemas/admin.py`, `agents/adapters/` |
| Source terms | every source ships disabled; terms URL stored per source; RemoteOK cannot be enabled until listings show its required attribution (409) | `api/admin.py` |
| Access rules | public APIs only (Greenhouse, Lever, Ashby job-board JSON); a polite identifying User-Agent; no logins, CAPTCHAs, paywalls or anti-bot workarounds; requests to any one host start at least 1 s apart within each worker process, separately for feeds and for apply-link checks (`PacedFetch`) | `agents/net.py`, `workers/runtime.py` |
| Apply links | a job is published only after its apply URL passes the public-URL check and answers; unsafe links put the job in `needs_review` | `agents/verify.py`, `agents/pipeline.py` |
| Prompt injection | job text is sent inside `<job>` delimiters with a system prompt that says it is data; the model can only return JSON, which is validated field by field and dropped where invalid | `ai_engine/services.py`, `ai_engine/schemas.py` |
| LLM authority | the AI only fills empty fields of a job being created; it cannot run SQL, change roles or delete jobs — those paths do not exist in its code | `ai_engine/` |
| API key | read from the environment only; the admin view says "set" or "not set"; never logged or stored with usage rows; the test suite blanks it | `ai_engine/euri.py`, `api/admin.py`, `tests/conftest.py` |
| Cost control | daily token budget checked before each call; a 403 quota answer pauses AI until the next UTC day | `ai_engine/euri.py` |
| Admin actions | admin and super-admin only; every control, settings change and source change audited | `api/admin.py` |
| Company identity | discovered jobs never attach to an unverified employer-registered company, so a look-alike sign-up cannot take over a real employer's listings | `agents/pipeline.py` |
| Job descriptions | HTML from feeds converted to plain text before storage; rendered as text | `agents/normalize.py` |

## Implemented in Phase 3

| Area | Control | Where |
|---|---|---|
| Resume files | type decided by content, ≤ 5 MB; PDFs with JavaScript, launch actions, embedded files, RichMedia or XFA refused; encrypted PDFs and > 50 pages refused; DOCX with macros, > 1,000 entries, > 50 MB uncompressed (from headers, never by unpacking) or unsafe paths refused | `app/resume/files.py` |
| Malware | every upload scanned by clamd before it is read or stored; an infected file is dropped; uploads fail closed (503) when the scanner is down or not configured — only development and test may switch scanning off, and such files are labelled "not scanned" | `app/resume/clamav.py`, `core/config.py` |
| Storage | resumes under `RESUME_ROOT` (outside media, mode 0600), random names, owner-only download as an attachment with `nosniff`; deleted with the resume or the account | `app/resume/storage.py`, `api/resumes.py` |
| Resume privacy | resume text never logged (errors carry codes); text and parsed details wiped after review or 7 days; AI help opt-in per upload; `ai_usage` stores counts only; account deletion strips address, name and content from sent-email records | `services/resumes.py`, `ai_engine/` |
| Prompt injection | resume text sent inside `<resume>` delimiters, capped at 12,000 characters, with a system prompt saying it is data; answers validated field by field and entry by entry | `ai_engine/services.py`, `ai_engine/schemas.py` |
| Profile changes | nothing from a resume reaches the profile without the candidate's apply request; the same profile validation applies | `services/resumes.py` |
| Unsubscribe tokens | HMAC-signed (SECRET_KEY) user + kind + scope; an alert scope is checked against its owner; tampered tokens → 400 | `app/notifications/tokens.py`, `api/email.py` |
| Email abuse | opt-in by default, at most 4 non-transactional emails a user a day and one instant alert an hour, never the same job twice, nothing for unverified or suppressed addresses | `app/notifications/` |
| Company identity | discovered jobs never attach to an unverified employer-registered company | `agents/pipeline.py` |

## Implemented in Phase 4

- **Admin sign-in** is separate from the public login: password, then a TOTP code (RFC 6238,
  30 s, ±1 step). The first sign-in enrols the authenticator. The pending step is a 5-minute,
  single-use HttpOnly cookie scoped to `/api/admin/auth`. Wrong codes are limited to 5 per 10
  minutes per account, and a used code cannot be replayed. A non-admin, a wrong password and an
  unknown email get the same answer.
- **Admin sessions** (`is_admin_session`, 8 h) come only from that flow. Every `/api/admin/*`
  route, including the Phase 2 agent routes, refuses any other session with 403
  `admin_session_required`, and checks a named permission on the server. Hiding a link is only a
  convenience.
- **TOTP secrets** are encrypted at rest with a key derived from `SECRET_KEY` (HKDF). Rotating
  `SECRET_KEY` makes every authenticator invalid: run `reset-mfa` for each admin afterwards.
- **No self-action, protected super admins:** nobody can act on their own account; super admins
  are managed only with the CLI; acting on an admin needs `admins.manage`.
- **Audit:** every admin change, plus each view of one person's details or email settings.
  Admin routes are limited to 300 requests a minute per admin.
- **Employer isolation:** every employer route resolves the caller's own company; another
  company's jobs, team and invites answer 404. Company edits are owner-only.
- **Invites:** 32-byte random tokens stored as SHA-256, 7 days, single use; accepting needs a
  verified email matching the invite.
- **Page views:** the beacon is CSRF-exempt by exact path pattern, stores no personal data, and
  keys its 30-minute window on an HMAC of the IP; bots are skipped.
- **Email previews** render in an iframe with an empty `sandbox` (no scripts), and sample values
  are escaped.

## Planned
- **Phase 5:** CSP with nonces, dependency scanning in CI (`pip-audit`, `npm audit`), backups
  with restore drills, secret management on the host.

## Reporting

Report vulnerabilities through the contact page with the subject "Security". Do not include
personal data of other users.
