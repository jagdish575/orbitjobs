# JobOrbit AI — Project plan

JobOrbit AI is a global job discovery platform. Its core is an engine that finds about 50 new,
verified, de-duplicated jobs a day from permitted sources and always sends candidates to the
employer's original application page. Everything shown on the site comes from the database.

Design: [superpowers/specs/2026-12-15-joborbit-ai-design.md](superpowers/specs/2026-12-15-joborbit-ai-design.md)
Phase 1 plan: [superpowers/plans/2026-12-15-phase-1-foundation.md](superpowers/plans/2026-12-15-phase-1-foundation.md)
Live status: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)

## Phases

| Phase | Scope | State |
|---|---|---|
| 1. Foundation and website | Stack, schema, auth, onboarding, candidate and employer profiles, 30 locales, job search and detail, original-URL Apply, public and legal pages, tests | Done (see status) |
| 2. AI job discovery engine | EURI provider, source adapters (Greenhouse, Lever, Ashby; RemoteOK built but blocked until attribution renders), SSRF-safe fetcher, extraction, four-layer dedup, verification, Celery schedules, daily 50-job target, admin agent controls, daily report | Done, branch `phase-2-discovery` (unmerged) |
| 3. Candidate intelligence | Resume upload (PDF/DOCX) and parsing with review-before-save, explainable matching, saved jobs, alerts, application tracking, email notification engine with digests and unsubscribe (bounce webhooks deferred: email is SMTP configuration only) | Done, branch `phase-3-candidate` (unmerged) |
| 4. Employer and admin | Employer job posting with validation, recruiter accounts, analytics; super-admin dashboards for users, jobs, companies, agents, AI monitoring, email, audit logs, system health; MFA | Done, branch `phase-4-employer-admin` (unmerged; final review pending) |
| 5. Production launch | SEO (sitemaps, structured data, landing pages), AdSense placements behind a flag, social publishing drafts with approval, subscription data model behind a flag, CI/CD, backups, monitoring, security hardening, performance budgets | Not started |

## Working rules

- Each phase ends with: application running, tests run and passing, migrations verified,
  responsive check, documents and IMPLEMENTATION_STATUS.md updated.
- No sample or placeholder jobs outside test databases. Test fixtures are labelled "(test data)".
- External integrations that lack credentials are built and documented, never faked.
- Translations of the interface are machine-made until native speakers review them; the site
  says so. Long-form and legal text stays in English.
