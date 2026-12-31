"""Operator commands. Usage: python -m app.cli create-admin --email you@example.com"""

import argparse
import getpass
import sys

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models import Role, User, UserRole
from app.services.audit import audit
from app.services.auth import find_user, now


def create_admin(db: Session, *, email: str, full_name: str, password: str) -> User:
    email = email.strip().lower()
    validate_password_strength(password, email=email)
    user = find_user(db, email)
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            email_verified_at=now(),
        )
        db.add(user)
    for role in (Role.admin, Role.super_admin):
        if role.value not in user.role_names:
            user.roles.append(UserRole(role=role))
    db.flush()
    audit(
        db, "admin.create", actor_id=None, target_type="user", target_id=str(user.id), source="cli"
    )
    return user


def reset_mfa(db: Session, email: str) -> User:
    """Clear an administrator's authenticator so the next admin sign-in enrols a new one.
    Their sessions end too, so a lost or stolen device stops working at once."""
    from app.services.auth import revoke_all_sessions

    user = find_user(db, email.strip().lower())
    if user is None or not ({"admin", "super_admin"} & user.role_names):
        raise ValueError("No administrator with that email.")
    user.mfa_secret = None
    user.mfa_enabled_at = None
    revoke_all_sessions(db, user)
    audit(
        db,
        "admin.mfa_reset",
        actor_id=None,
        target_type="user",
        target_id=str(user.id),
        source="cli",
    )
    return user


# Test-only credentials: e2e_fixtures refuses to run unless ENV=test.
E2E_ADMIN_PASSWORD = "obsidian-lantern-93"  # noqa: S105
E2E_ADMIN_TOTP = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"  # noqa: S105 - authenticator secret for e2e

FIXTURE_COMPANIES = [
    ("fixture-orbital-robotics", "Orbital Robotics (test data)", "Robotics", "DE", "Berlin"),
    ("fixture-lumen-health", "Lumen Health (test data)", "Healthcare", "IN", "Pune"),
    ("fixture-northwind-finance", "Northwind Finance (test data)", "Finance", "US", "Austin"),
]
# (slug, company index, title, category, workplace, employment, location, country, status,
#  salary (min, max, currency, period) | None, skills, has_apply_url, days_ago)
FIXTURE_JOBS = [
    (
        "fixture-python-developer",
        0,
        "Senior Python Developer",
        "software-development",
        "hybrid",
        "full_time",
        "Berlin, Germany",
        "DE",
        "active",
        (70000, 90000, "EUR", "year"),
        ["Python", "FastAPI", "PostgreSQL"],
        True,
        1,
    ),
    (
        "fixture-ml-engineer",
        0,
        "Machine Learning Engineer",
        "ai-machine-learning",
        "remote",
        "full_time",
        "Remote, Europe",
        "DE",
        "active",
        None,
        ["Python", "PyTorch"],
        True,
        3,
    ),
    (
        "fixture-staff-nurse",
        1,
        "Staff Nurse, ICU",
        "healthcare",
        "onsite",
        "full_time",
        "Pune, India",
        "IN",
        "active",
        (600000, 900000, "INR", "year"),
        ["Critical care"],
        True,
        2,
    ),
    (
        "fixture-data-analyst",
        1,
        "Data Analyst",
        "data-science",
        "hybrid",
        "contract",
        "Pune, India",
        "IN",
        "verified",
        None,
        ["SQL", "Power BI"],
        True,
        6,
    ),
    (
        "fixture-support-specialist",
        2,
        "Customer Support Specialist",
        "customer-support",
        "remote",
        "part_time",
        "Remote, US",
        "US",
        "active",
        (22, 28, "USD", "hour"),
        ["Zendesk"],
        True,
        0,
    ),
    (
        "fixture-risk-analyst",
        2,
        "Credit Risk Analyst",
        "finance",
        "onsite",
        "full_time",
        "Austin, TX, United States",
        "US",
        "active",
        (95000, 120000, "USD", "year"),
        ["SQL", "Python"],
        True,
        12,
    ),
    (
        "fixture-arabic-engineer",
        0,
        "مهندس برمجيات",
        "software-development",
        "remote",
        "full_time",
        "Remote",
        "AE",
        "active",
        None,
        ["Go"],
        True,
        4,
    ),
    (
        "fixture-no-apply-link",
        2,
        "Operations Associate",
        "operations",
        "onsite",
        "temporary",
        "Austin, TX, United States",
        "US",
        "active",
        None,
        [],
        False,
        5,
    ),
    (
        "fixture-expired-role",
        1,
        "Pharmacist",
        "healthcare",
        "onsite",
        "full_time",
        "Pune, India",
        "IN",
        "expired",
        None,
        [],
        True,
        40,
    ),
    (
        "fixture-closed-role",
        0,
        "Embedded Engineer",
        "engineering",
        "onsite",
        "full_time",
        "Berlin, Germany",
        "DE",
        "closed",
        None,
        ["C++"],
        True,
        50,
    ),
]


def e2e_fixtures(db: Session) -> int:
    """Load clearly labelled test data for end-to-end tests. Refuses unless ENV=test."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.core.config import get_settings
    from app.core.text import skill_key
    from app.models import Company, Job, JobCategory, JobSkill, Skill, VerificationStatus

    if get_settings().ENV != "test":
        print("e2e-fixtures only runs with ENV=test.", file=sys.stderr)
        raise SystemExit(2)
    companies = []
    for slug, name, industry, country, city in FIXTURE_COMPANIES:
        company = db.scalar(select(Company).where(Company.slug == slug))
        if company is None:
            company = Company(
                slug=slug,
                name=name,
                industry=industry,
                country=country,
                city=city,
                website="https://example.com",
                description="Fixture company used only by automated tests.",
                verification_status=VerificationStatus.verified,
            )
            db.add(company)
            db.flush()
        companies.append(company)
    from app.core.mfa import encrypt_secret
    from app.models import JobSource

    e2e_admin = find_user(db, "admin@example.com") or create_admin(
        db, email="admin@example.com", full_name="E2E Admin", password=E2E_ADMIN_PASSWORD
    )
    if e2e_admin.mfa_enabled_at is None:  # also for an admin from before Phase 4
        e2e_admin.mfa_secret = encrypt_secret(E2E_ADMIN_TOTP)
        e2e_admin.mfa_enabled_at = now()
    if db.scalar(select(JobSource.id).where(JobSource.identifier == "fixture-board")) is None:
        db.add(
            JobSource(
                kind="greenhouse",
                identifier="fixture-board",
                company_name="Fixture Source (test data)",
                enabled=False,
                terms_url="https://developers.greenhouse.io/job-board.html",
            )
        )
    created = 0
    for (
        slug,
        ci,
        title,
        category,
        workplace,
        employment,
        location,
        country,
        status,
        salary,
        skills,
        has_apply,
        days_ago,
    ) in FIXTURE_JOBS:
        if db.scalar(select(Job.id).where(Job.slug == slug)):
            continue
        when = now() - timedelta(days=days_ago)
        job = Job(
            slug=slug,
            company_id=companies[ci].id,
            title=title,
            description=f"{title} at {companies[ci].name}.\n\nThis is fixture text for "
            "automated tests. It is not a real vacancy.",
            description_lang="ar" if slug == "fixture-arabic-engineer" else "en",
            location_text=location,
            country=country,
            workplace_type=workplace,
            employment_type=employment,
            status=status,
            application_url=f"https://example.com/apply/{slug}" if has_apply else None,
            source_url=f"https://example.com/jobs/{slug}",
            posted_at=when,
            first_discovered_at=when,
            last_verified_at=when,
            category_id=db.scalar(select(JobCategory.id).where(JobCategory.slug == category)),
        )
        if salary:
            job.salary_min, job.salary_max, job.salary_currency, job.salary_period = salary
        for name in skills:
            skill = db.scalar(select(Skill).where(Skill.slug == skill_key(name)))
            if skill is None:
                skill = Skill(name=name, slug=skill_key(name))
                db.add(skill)
                db.flush()
            job.skills.append(JobSkill(skill_id=skill.id))
        db.add(job)
        created += 1
    db.flush()
    return created


def e2e_run_alerts(db: Session, transport=None) -> dict:
    """End-to-end tests only: publish one labelled fixture job now, run the instant alerts and
    send the queued emails, so a test can follow an alert into Mailpit. Refuses unless ENV=test."""
    import uuid
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.config import get_settings
    from app.core.email import smtp_transport
    from app.models import Company, Job
    from app.notifications.producers import run_alerts
    from app.notifications.sender import send_due

    if get_settings().ENV != "test":
        print("e2e-run-alerts only runs with ENV=test.", file=sys.stderr)
        raise SystemExit(2)
    company = db.scalar(select(Company).where(Company.slug == FIXTURE_COMPANIES[0][0]))
    if company is None:
        company = Company(
            slug="fixture-alerts",
            name="Fixture Alerts Co (test data)",
            verification_status="verified",
        )
        db.add(company)
        db.flush()
    token = uuid.uuid4().hex[:6]
    now = datetime.now(UTC)
    for leftover in db.scalars(select(Job).where(Job.slug.like("fixture-alert-job-%"))):
        leftover.status = "closed"
    job = Job(
        slug=f"fixture-alert-job-{token}",
        company_id=company.id,
        title=f"Fixture alert job {token} (test data)",
        description="Fixture alert job (test data). Published by e2e-run-alerts for automated "
        "tests. It is not a real vacancy.",
        description_lang="en",
        location_text="Berlin, Germany",
        country="DE",
        workplace_type="remote",
        employment_type="full_time",
        status="active",
        application_url=f"https://example.com/apply/fixture-alert-{token}",
        source_url=f"https://example.com/jobs/fixture-alert-{token}",
        posted_at=now,
        first_discovered_at=now,
        last_verified_at=now,
        published_at=now,
    )
    db.add(job)
    db.flush()
    queued = run_alerts(db, "instant", now)
    sent = send_due(db, transport=transport or smtp_transport, now=now)
    job.status = "closed"  # used once; keeps the fixture counts other tests rely on
    db.flush()
    return {"queued": queued, "sent": sent}


STARTER_FILE = (
    __import__("pathlib").Path(__file__).resolve().parent / "data" / "starter_sources.json"
)


def seed_sources(db: Session) -> int:
    """Insert starter sources that don't exist yet. Always disabled: an admin enables each one."""
    import json

    from sqlalchemy import select

    from app.models import JobSource

    data = json.loads(STARTER_FILE.read_text())["sources"]
    existing = {(str(k), i) for k, i in db.execute(select(JobSource.kind, JobSource.identifier))}
    added = 0
    for entry in data:
        if (entry["kind"], entry["identifier"]) in existing:
            continue
        db.add(
            JobSource(
                kind=entry["kind"],
                identifier=entry["identifier"],
                company_name=entry["company_name"],
                terms_url=entry["terms_url"],
                enabled=False,
            )
        )
        added += 1
    db.flush()
    return added


def check_sources(db: Session) -> list[tuple[str, int, str | None]]:
    """Fetch every source once (no writes) and report how many jobs each returns."""
    from sqlalchemy import select

    from agents.adapters import ADAPTERS, AdapterError
    from agents.net import FetchError
    from app.models import JobSource

    results = []
    for source in db.scalars(select(JobSource).order_by(JobSource.kind, JobSource.identifier)):
        try:
            results.append(
                (
                    f"{source.kind}:{source.identifier}",
                    len(ADAPTERS[source.kind].fetch(source)),
                    None,
                )
            )
        except (FetchError, AdapterError) as err:
            results.append((f"{source.kind}:{source.identifier}", 0, str(err)))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    ca = sub.add_parser("create-admin", help="Create or promote a super administrator")
    ca.add_argument("--email", required=True)
    ca.add_argument("--name", default="Administrator")
    rm = sub.add_parser("reset-mfa", help="Clear an administrator's authenticator app")
    rm.add_argument("--email", required=True)
    sub.add_parser("e2e-fixtures", help="Load labelled test data (ENV=test only)")
    sub.add_parser("seed-sources", help="Load the starter job sources (disabled)")
    sub.add_parser(
        "e2e-run-alerts", help="Publish a fixture job and send instant alerts (ENV=test only)"
    )
    sub.add_parser("check-sources", help="Fetch every source once and report job counts")
    args = parser.parse_args(argv)

    if args.command == "seed-sources":
        with SessionLocal() as db:
            added = seed_sources(db)
            db.commit()
        print(f"Added {added} sources (disabled). Review their terms, then enable them in /admin.")
        return 0
    if args.command == "check-sources":
        with SessionLocal() as db:
            for name, count, error in check_sources(db):
                print(f"{name:40} {count:5}  {error or ''}")
        return 0
    if args.command == "e2e-run-alerts":
        with SessionLocal() as db:
            result = e2e_run_alerts(db)
            db.commit()
        print(f"Queued {result['queued']} alert emails, sent {result['sent']}.")
        return 0
    if args.command == "reset-mfa":
        with SessionLocal() as db:
            try:
                user = reset_mfa(db, args.email)
            except ValueError as err:
                print(str(err), file=sys.stderr)
                return 1
            db.commit()
        print(f"Authenticator cleared for {user.email}. They set up a new one at the next sign-in.")
        return 0
    if args.command == "e2e-fixtures":
        with SessionLocal() as db:
            count = e2e_fixtures(db)
            db.commit()
        print(f"Loaded {count} fixture jobs.")
        return 0

    if args.command == "create-admin":
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
        with SessionLocal() as db:
            try:
                user = create_admin(db, email=args.email, full_name=args.name, password=password)
            except ValueError as err:
                print(str(err), file=sys.stderr)
                return 1
            db.commit()
            print(f"Super administrator ready: {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
