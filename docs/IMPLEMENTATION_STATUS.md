# Implementation status

Last updated: 2026-12-15 · Branch `phase-1-foundation`

## Verification run for Phase 1

| Suite | Result |
|---|---|
| Backend pytest | **110 passed** (auth, roles, profiles, uploads, employer, jobs search and filters, apply redirect, public endpoints, migrations, security primitives, CLI) |
| Frontend Vitest | **148 passed** (30-locale completeness, placeholders and rich-text tags, components, schemas, filters, open-redirect guard) |
| Playwright e2e | **43 passed** at 1440, 768 and 375 px against the live stack with fixtures |
| ESLint / ruff | clean |
| `next build` | succeeds |
| Docker images | backend and frontend build; backend container health check returns 200 |
| Migrations | upgrade → downgrade → upgrade verified in tests |
| Manual browser checks | homepage (en, ar mobile), registration → email → verification → sign in → onboarding, employer dashboard, candidate profile save, job search, job detail, RTL detail page |

## Phase 1 — Foundation and website: done

- [x] Docker Compose stack (Postgres 18, Redis 7, Mailpit, backend, frontend)
- [x] Schema and migrations for Phase 1 tables, category taxonomy seed
- [x] Registration with role choice, email verification, sign in/out, forgot/reset password, account deletion
- [x] Secure sessions, CSRF, rate limits, lockout without account enumeration, audit log
- [x] Onboarding ("What brings you to JobOrbit AI?"), adding the second role
- [x] Candidate profile builder with every field from the brief and completion percentage
- [x] Employer registration, company profile (pending verification), logo upload
- [x] Job search with keyword, location, country, company, skill, workplace, employment, experience, salary, date, category, sort and pagination
- [x] Job detail with every field from the brief; Apply goes to the original URL with click tracking
- [x] Companies, company detail, categories, remote jobs, career resources (3 original articles), about, contact, privacy, terms, cookies
- [x] Homepage sections, all backed by real API data with honest empty states
- [x] 30 locales, language switcher in navbar and settings, preference stored on the account, RTL for Arabic and Urdu, locale-aware dates, numbers and currency
- [x] Eight project documents

### Known limits in Phase 1

- No jobs exist outside test databases until Phase 2 adds discovery. The live homepage says so.
- Translations are machine-made and labelled; native-speaker review is needed. Career articles and legal texts are English-only by design.
- Legal pages contain an explicit placeholder for the operator's legal name, address and jurisdiction. Counsel should review them before launch.
- Email subjects are English in all locales; localized email bodies come with the Phase 3 email engine.
- Newsletter unsubscribe links arrive with the Phase 3 email engine.
- A layout guard sends signed-out users to `/login?next=/<role>/dashboard` rather than the exact deep link.

## Acceptance criteria (brief §16)

| Criterion | Status |
|---|---|
| Candidate registration works | ✅ Phase 1 (e2e) |
| Employer registration works | ✅ Phase 1 (e2e) |
| User roles are enforced | ✅ Phase 1 (backend dependencies + tests) |
| Candidate profile is editable | ✅ Phase 1 (e2e) |
| Resume upload and parsing work | ⏳ Phase 3 |
| English and language switching work | ✅ Phase 1 (e2e incl. RTL) |
| Job search works | ✅ Phase 1 (e2e) |
| Company pages work | ✅ Phase 1 |
| Original application redirects work | ✅ Phase 1 (e2e checks the 302 target) |
| Discovery agents run on a schedule | ⏳ Phase 2 |
| Daily collection target configurable, default 50 | ⏳ Phase 2 |
| Duplicate detection works | ⏳ Phase 2 |
| Job verification works | ⏳ Phase 2 |
| Jobs are not published without required validation | ◐ Search shows only `active`/`verified`; the validation pipeline is Phase 2 |
| Agent failures are recoverable | ⏳ Phase 2 |
| Admin can start, stop and pause agents | ⏳ Phase 2/4 |
| Admin can manage sources and jobs | ⏳ Phase 4 |
| Admin can manage users and companies | ⏳ Phase 4 (admin accounts exist via CLI) |
| AI API monitoring works | ⏳ Phase 2/4 |
| AI matching works | ⏳ Phase 3 |
| Email notifications work | ◐ Transactional emails (verify, reset, account exists, password changed, deleted, newsletter confirm) work via SMTP; alerts and digests are Phase 3 |
| Employer dashboard works | ◐ Company status and editing done; job posting and analytics Phase 4 |
| Subscription architecture exists, billing disabled | ⏳ Phase 5 |
| AdSense placements ready but disabled | ⏳ Phase 5 |
| Website is responsive | ✅ e2e overflow checks at 375/768/1440 |
| Security tests pass | ◐ Phase 1 security tests pass; SSRF/upload-scanning arrive with their features |
| Performance is tested | ⏳ Phase 5 (Lighthouse budgets) |
| Deployment documentation is complete | ◐ Single-server guide written; CI/CD Phase 5 |
| Database backups are configured | ⏳ Phase 5 |

## Blocked on credentials or decisions

- **EURI API key** (Phase 2): set `EURI_API_KEY`. Free tier is 10,000 tokens/day, so extraction is rule-based first and AI fills gaps.
- **SMTP provider** for production email.
- **Operator legal details** for the privacy policy and terms.
- **Source approval**: each Phase 2 job source ships disabled until someone has read and accepted its terms.
