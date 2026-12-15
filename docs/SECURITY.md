# Security

## Implemented in Phase 1

| Area | Control | Where |
|---|---|---|
| Passwords | Argon2id (m=19 MiB, t=2, p=1), rehash on login when parameters change; min 10 chars, rejects the 10k most common passwords (also with trailing digits/symbols stripped) and passwords containing the email name | `app/core/security.py` |
| Sessions | random 32-byte tokens, only SHA-256 stored; HttpOnly, SameSite=Lax, Secure outside dev/test; rotated on login; revoked on logout, reset and deletion | `services/auth.py`, `api/auth.py` |
| CSRF | double-submit cookie, constant-time compare, all non-GET routes | `core/csrf.py` |
| Brute force | per-IP limits and a per-email failure counter that also applies to unknown emails, so lockout doesn't reveal which accounts exist; equal-time hashing for unknown emails | `api/auth.py` |
| Enumeration | register and forgot-password give the same response whether or not the account exists; the owner gets an "account exists" email instead | `api/auth.py` |
| Tokens | verify 48 h, reset 60 min, single use; using one invalidates its siblings | `services/auth.py` |
| RBAC | server-side `require_roles`; admin roles cannot be self-assigned (CLI only); employers cannot set verification status | `api/deps.py` |
| Input validation | Pydantic on every body and query; ISO country/currency allow-lists; URL fields http(s) only; LinkedIn/GitHub host checks that reject look-alikes (`linkedin.com.evil.com`) | `schemas/` |
| Uploads | content sniffing (not extension), 2 MB cap, Pillow verify + decompression-bomb guard, re-encode to WebP (drops metadata and payloads), random names, strict key regex when serving | `services/uploads.py`, `api/media.py` |
| Open redirects | Apply only redirects to `http`/`https` URLs on open jobs; post-login `next` must be a same-site relative path | `services/job_search.py`, `frontend/src/lib/auth.ts` |
| XSS | React escaping; job descriptions rendered as text (never `dangerouslySetInnerHTML`); email templates escape every value | frontend, `core/email.py` |
| SQL injection | SQLAlchemy parameters everywhere; LIKE wildcards escaped | `services/job_search.py` |
| Headers | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on both apps; HSTS from the API outside dev/test | `main.py`, `next.config.ts` |
| Privacy | click IPs stored as HMAC; logs redact keys that look like secrets; account deletion anonymises PII and keeps audit integrity | `models/misc.py`, `core/logging.py` |
| Audit | registration, verification, login, password reset, role grants, company creation, deletion, admin creation | `services/audit.py` |
| Bots | contact-form honeypot; rate limits on all public write endpoints | `api/public.py` |

## Planned

- **Phase 2:** SSRF-safe fetcher (scheme allow-list, DNS resolution with private, loopback,
  link-local and metadata ranges blocked, re-checked on every redirect, size and time caps);
  source terms tracked per adapter; scraped text treated as data, never as instructions to the LLM;
  LLM output validated against Pydantic schemas and never allowed to run SQL or change permissions.
- **Phase 3:** PDF/DOCX validation and malware scanning (ClamAV) for resumes, resume content
  excluded from logs, retention rules.
- **Phase 4:** separate admin sign-in, TOTP MFA, shorter admin sessions (already 8 h), admin
  action audit views.
- **Phase 5:** CSP with nonces, dependency scanning in CI (`pip-audit`, `npm audit`), backups
  with restore drills, secret management on the host.

## Reporting

Report vulnerabilities through the contact page with the subject "Security". Do not include
personal data of other users.
