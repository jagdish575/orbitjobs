"""The curated skill vocabulary, and finding those skills in job and resume text.

Only the curated list (app/data/skills.json) is matched in text. Skills candidates type freely
stay on their profiles but never tag jobs, so one user's typo cannot label every job.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.text import skill_key

# Bump when skills.json changes: the backfill task re-tags jobs tagged with an older version.
SKILLS_VERSION = 1

_DATA = Path(__file__).resolve().parents[1] / "data" / "skills.json"
# A term must not touch letters, digits or the symbols that are part of names like C++ or C#.
_BEFORE = r"(?<![\w+#])"
_AFTER = r"(?![\w+#]|\.\w)"


@lru_cache
def curated() -> list[dict]:
    return json.loads(_DATA.read_text(encoding="utf-8"))


@lru_cache
def _patterns() -> list[tuple[str, re.Pattern]]:
    return [(slug, pattern) for slug, _, pattern in _matchers()]


@lru_cache
def _matchers() -> list[tuple[str, tuple[str, ...], re.Pattern]]:
    """(slug, lowercase terms for a cheap substring pre-check, compiled pattern)."""
    out = []
    for entry in curated():
        terms = list(entry["aliases"])
        if not entry.get("name_ambiguous"):
            terms.append(entry["name"])
        if not terms:
            continue
        body = "|".join(
            re.escape(t).replace(r"\ ", r"\s+") for t in sorted(terms, key=len, reverse=True)
        )
        flags = 0 if entry.get("case") else re.IGNORECASE
        lowered = tuple(" ".join(t.lower().split()) for t in terms)
        out.append((entry["slug"], lowered, re.compile(f"{_BEFORE}(?:{body}){_AFTER}", flags)))
    return out


@lru_cache
def _by_lower_term() -> dict[str, str]:
    table = {}
    for entry in curated():
        for term in [entry["name"], *entry["aliases"]]:
            table.setdefault(term.strip().lower(), entry["slug"])
        table.setdefault(entry["slug"], entry["slug"])
    return table


@lru_cache
def _names() -> dict[str, str]:
    return {e["slug"]: e["name"] for e in curated()}


def canonical_slug(name: str) -> str | None:
    """The curated slug for a skill a person typed ("React.js" → "react"), or None."""
    return _by_lower_term().get(" ".join(name.split()).lower())


def skills_for_text(title: str, text: str) -> list[str]:
    haystack = f"{title}\n{text}"
    flat = " ".join(haystack.lower().split())
    return [
        slug
        for slug, terms, pattern in _matchers()
        if any(t in flat for t in terms) and pattern.search(haystack)
    ]


def ensure_skill_rows(db: Session, slugs: list[str]):
    from app.models import Skill

    existing = {s.slug: s for s in db.scalars(select(Skill).where(Skill.slug.in_(slugs)))}
    rows = []
    for slug in slugs:
        skill = existing.get(slug)
        if skill is None:
            skill = Skill(name=_names().get(slug, slug), slug=skill_key(_names().get(slug, slug)))
            db.add(skill)
            existing[slug] = skill
        rows.append(skill)
    db.flush()
    return rows


_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+|\s*[•·▪●◦]\s*")


def _sentences(text: str) -> list[str]:
    return [" ".join(p.split()).lower() for p in _SENTENCE.split(text or "") if p.strip()]


def _boilerplate(db: Session, job) -> set[str]:
    """Sentences that repeat across most of the company's other jobs: footers, mission
    statements, legal notices. A skill named only there is not a requirement of this job."""
    from app.models import Job

    siblings = db.scalars(
        select(Job.description)
        .where(Job.company_id == job.company_id, Job.id != job.id)
        .order_by(Job.first_discovered_at.desc())
        .limit(50)
    ).all()
    if len(siblings) < 2:
        return set()
    counts: dict[str, int] = {}
    for text in siblings:
        for sentence in set(_sentences(text)):
            counts[sentence] = counts.get(sentence, 0) + 1
    needed = max(2, (len(siblings) + 1) // 2)
    return {s for s, n in counts.items() if n >= needed}


def job_requirement_text(db: Session, job) -> str:
    common = _boilerplate(db, job)
    parts = _SENTENCE.split(job.description or "")
    return "\n".join(p for p in parts if " ".join(p.split()).lower() not in common)


def tag_job(db: Session, job) -> None:
    from app.models import JobSkill

    slugs = skills_for_text(job.title or "", job_requirement_text(db, job))
    db.execute(delete(JobSkill).where(JobSkill.job_id == job.id))
    for skill in ensure_skill_rows(db, slugs):
        db.add(JobSkill(job_id=job.id, skill_id=skill.id))
    job.skills_version = SKILLS_VERSION
    db.flush()
    db.expire(job, ["skills"])


def retag_stale(db: Session, limit: int = 2000) -> int:
    """Tag jobs not yet tagged with this version of the list. Runs after each discovery run,
    when a company's other new jobs exist to tell its boilerplate apart."""
    from app.models import Job

    jobs = (
        db.scalars(select(Job).where(Job.skills_version < SKILLS_VERSION).limit(limit))
        .unique()
        .all()
    )
    for job in jobs:
        tag_job(db, job)
    return len(jobs)
