"""Test-only data builders. Never imported by application code."""

import itertools
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.text import skill_key
from app.models import Company, Job, JobCategory, JobSkill, Skill, VerificationStatus

_seq = itertools.count(1)


def make_company(db: Session, name: str = "Acme", **kw) -> Company:
    slug = kw.pop("slug", f"{name.lower().replace(' ', '-')}-{next(_seq)}")
    status = kw.pop("verification_status", VerificationStatus.verified)
    company = Company(name=name, slug=slug, verification_status=status, **kw)
    db.add(company)
    db.flush()
    return company


def make_job(
    db: Session,
    company: Company | None = None,
    *,
    skills: list[str] = (),
    category: str | None = None,
    days_ago: int = 0,
    **kw,
) -> Job:
    company = company or make_company(db)
    n = next(_seq)
    defaults = dict(
        slug=f"job-{n}",
        title="Software Engineer",
        description="Build things.",
        location_text="Berlin, Germany",
        city="Berlin",
        country="DE",
        workplace_type="onsite",
        employment_type="full_time",
        status="active",
        application_url=f"https://careers.example.com/jobs/{n}",
        source_url=f"https://boards.example.com/acme/{n}",
        posted_at=datetime.now(UTC) - timedelta(days=days_ago),
    )
    defaults.update(kw)
    defaults.setdefault("first_discovered_at", defaults["posted_at"])
    job = Job(company_id=company.id, **defaults)
    if category:
        job.category_id = db.scalar(select(JobCategory.id).where(JobCategory.slug == category))
    for name in skills:
        skill = db.scalar(select(Skill).where(Skill.slug == skill_key(name)))
        if skill is None:
            skill = Skill(name=name, slug=skill_key(name))
            db.add(skill)
            db.flush()
        job.skills.append(JobSkill(skill_id=skill.id))
    db.add(job)
    db.flush()
    return job
