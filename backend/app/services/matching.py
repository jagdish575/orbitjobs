"""Explainable matching between a candidate profile and a job. Pure functions, no AI.

Each factor scores 0–1 from data both sides actually have. Factors without data are left out
and the remaining weights are rescaled; with fewer than two factors there is no score at all,
so an empty profile never shows "0% match" or a flattering guess."""

from dataclasses import dataclass, field

from app.core.text import skill_key, title_tokens
from app.resume.skills import canonical_slug

NOT_A_PREDICTION = (
    "This compares your profile with the job's text; it is not a prediction of being hired."
)
WEIGHTS = {
    "skills": 40,
    "title": 20,
    "experience": 15,
    "location": 15,
    "employment": 5,
    "salary": 5,
}
MIN_FACTORS = 2
MAX_MISSING = 8


@dataclass(frozen=True)
class ProfileView:
    skills: frozenset[str]
    titles: tuple[str, ...]
    years: int | None
    country: str | None
    city: str | None
    preferred_countries: tuple[str, ...]
    workplace_types: tuple[str, ...]
    employment_types: tuple[str, ...]
    salary_min: int | None
    salary_currency: str | None
    salary_period: str | None

    @staticmethod
    def skill_slugs(names) -> set[str]:
        return {canonical_slug(n) or skill_key(n) for n in names if n and n.strip()}

    @classmethod
    def empty(cls) -> "ProfileView":
        return cls(frozenset(), (), None, None, None, (), (), (), None, None, None)

    @classmethod
    def from_profile(cls, profile) -> "ProfileView":
        titles = tuple(t for t in [profile.current_title, *(profile.preferred_titles or [])] if t)
        return cls(
            skills=frozenset(cls.skill_slugs(cs.skill.name for cs in profile.skills)),
            titles=titles,
            years=profile.years_experience,
            country=profile.country,
            city=profile.city,
            preferred_countries=tuple(profile.preferred_countries or ()),
            workplace_types=tuple(profile.workplace_types or ()),
            employment_types=tuple(profile.employment_types or ()),
            salary_min=profile.preferred_salary_min,
            salary_currency=profile.preferred_salary_currency,
            salary_period=profile.preferred_salary_period,
        )


@dataclass
class Factor:
    name: str
    weight: int
    score: float
    detail: dict = field(default_factory=dict)


@dataclass
class MatchResult:
    percent: int
    factors: list[Factor]
    matching_skills: list[str]
    missing_skills: list[str]


def _value(v) -> str | None:
    return None if v is None else str(getattr(v, "value", v))


def _skills(view: ProfileView, job) -> tuple[Factor | None, list[str], list[str]]:
    job_skills = [(js.skill.slug, js.skill.name) for js in job.skills]
    if not job_skills or not view.skills:
        return None, [], []
    have = [name for slug, name in job_skills if slug in view.skills]
    missing = [name for slug, name in job_skills if slug not in view.skills]
    score = round(len(have) / len(job_skills), 4)
    detail = {"matched": len(have), "total": len(job_skills)}
    return Factor("skills", WEIGHTS["skills"], score, detail), have, missing[:MAX_MISSING]


def _title(view: ProfileView, job) -> Factor | None:
    job_words = title_tokens(job.title)
    if not view.titles or not job_words:
        return None
    best = max(len(title_tokens(t) & job_words) / len(job_words) for t in view.titles)
    return Factor("title", WEIGHTS["title"], round(best, 4))


def _experience(view: ProfileView, job) -> Factor | None:
    low, high = job.experience_min, job.experience_max
    if view.years is None or (low is None and high is None):
        return None
    gap = 0
    if low is not None and view.years < low:
        gap = low - view.years
    elif high is not None and view.years > high:
        gap = view.years - high
    detail = {"years": view.years, "min": low, "max": high}
    return Factor("experience", WEIGHTS["experience"], max(0.0, 1 - 0.25 * gap), detail)


def _location(view: ProfileView, job) -> Factor | None:
    places = {c for c in (view.country, *view.preferred_countries) if c}
    if not places:
        return None
    workplace = _value(job.workplace_type)
    if workplace == "remote":
        ok = job.country is None or job.country in places
        score, kind = (1.0, "remote_ok") if ok else (0.25, "remote_elsewhere")
    elif (
        job.city
        and view.city
        and job.city.strip().lower() == view.city.strip().lower()
        and (job.country in (None, view.country))
    ):
        score, kind = 1.0, "same_city"
    elif job.country in places:
        score, kind = 0.75, "same_country"
    else:
        score, kind = 0.0, "elsewhere"
    if view.workplace_types and workplace and workplace not in view.workplace_types:
        score, kind = score / 2, f"{kind}_workplace_mismatch"
    return Factor("location", WEIGHTS["location"], score, {"kind": kind})


def _employment(view: ProfileView, job) -> Factor | None:
    kind = _value(job.employment_type)
    if not view.employment_types or not kind:
        return None
    return Factor(
        "employment", WEIGHTS["employment"], 1.0 if kind in view.employment_types else 0.0
    )


def _salary(view: ProfileView, job) -> Factor | None:
    top = job.salary_max or job.salary_min
    if (
        view.salary_min is None
        or top is None
        or not view.salary_currency
        or job.salary_currency != view.salary_currency
        or (view.salary_period and _value(job.salary_period) != view.salary_period)
    ):
        return None
    return Factor("salary", WEIGHTS["salary"], 1.0 if top >= view.salary_min else 0.0)


def score_job(view: ProfileView, job) -> MatchResult | None:
    skills, have, missing = _skills(view, job)
    factors = [
        f
        for f in (
            skills,
            _title(view, job),
            _experience(view, job),
            _location(view, job),
            _employment(view, job),
            _salary(view, job),
        )
        if f is not None
    ]
    if len(factors) < MIN_FACTORS or not {"skills", "title"} & {f.name for f in factors}:
        return None  # minor factors alone (pay, contract type) must not read as a strong match
    total = sum(f.weight for f in factors)
    percent = round(100 * sum(f.weight * f.score for f in factors) / total)
    return MatchResult(percent, factors, have, missing)


# -- queries ------------------------------------------------------------------------------------

RECOMMEND_MIN = 50
RECOMMEND_POOL = 2000
RECOMMEND_DAYS = 30
CACHE_S = 600


def match_out(result: MatchResult):
    from app.schemas.matching import FactorOut, MatchOut

    return MatchOut(
        percent=result.percent,
        factors=[
            FactorOut(name=f.name, weight=f.weight, score=f.score, detail=f.detail)
            for f in result.factors
        ],
        matching_skills=result.matching_skills,
        missing_skills=result.missing_skills,
        note=NOT_A_PREDICTION,
    )


def view_for(db, user) -> ProfileView:
    from app.services.profile import get_or_create_profile

    return ProfileView.from_profile(get_or_create_profile(db, user))


def _cache_key(user_id, view: ProfileView) -> str:
    import hashlib

    fingerprint = repr(
        (
            sorted(view.skills),
            view.titles,
            view.years,
            view.country,
            view.city,
            sorted(view.preferred_countries),
            sorted(view.workplace_types),
            sorted(view.employment_types),
            view.salary_min,
            view.salary_currency,
            view.salary_period,
        )
    )
    return f"rec:{user_id}:{hashlib.sha256(fingerprint.encode()).hexdigest()[:16]}"


def recommended_ids(db, user, redis_client) -> list[tuple[str, int]]:
    """(job id, percent) for open jobs from the last 30 days scoring at least 50, best first.
    Cached per user and profile contents for 10 minutes."""
    import json
    from datetime import UTC, datetime, timedelta

    import redis as redis_lib
    from sqlalchemy import func, select

    from app.models import PUBLIC_STATUSES, Job

    view = view_for(db, user)
    key = _cache_key(user.id, view)
    try:
        cached = redis_client.get(key)
        if cached:
            return [tuple(x) for x in json.loads(cached)]
    except redis_lib.RedisError:
        pass
    seen_at = func.coalesce(Job.published_at, Job.posted_at, Job.first_discovered_at)
    since = datetime.now(UTC) - timedelta(days=RECOMMEND_DAYS)
    jobs = (
        db.scalars(
            select(Job)
            .where(Job.status.in_(PUBLIC_STATUSES), seen_at >= since)
            .order_by(seen_at.desc())
            .limit(RECOMMEND_POOL)
        )
        .unique()
        .all()
    )
    scored = []
    for position, job in enumerate(jobs):
        result = score_job(view, job)
        if result and result.percent >= RECOMMEND_MIN:
            scored.append((str(job.id), result.percent, position))
    scored.sort(key=lambda t: (-t[1], t[2]))
    out = [(job_id, percent) for job_id, percent, _ in scored]
    try:
        redis_client.set(key, json.dumps(out), ex=CACHE_S)
    except redis_lib.RedisError:
        pass
    return out
