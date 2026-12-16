from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.text import skill_key
from app.models import CandidateProfile, CandidateSkill, Skill, User
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut
from app.services.uploads import media_url

# Weights sum to 100. See docs/superpowers/plans (Task 6).
_WEIGHTS: list[tuple[int, object]] = [
    (5, lambda p, u: bool(u.full_name)),
    (10, lambda p, u: bool(p.headline)),
    (5, lambda p, u: bool(p.photo_key)),
    (5, lambda p, u: bool(p.phone)),
    (10, lambda p, u: bool(p.country and p.city)),
    (5, lambda p, u: bool(p.current_title)),
    (15, lambda p, u: len(p.experience or []) >= 1),
    (10, lambda p, u: len(p.education or []) >= 1),
    (15, lambda p, u: len(p.skills or []) >= 3),
    (5, lambda p, u: len(p.preferred_titles or []) >= 1),
    (5, lambda p, u: bool(p.employment_types and p.workplace_types)),
    (5, lambda p, u: bool(p.linkedin_url or p.github_url or p.portfolio_url)),
    (5, lambda p, u: bool(p.availability)),
]
assert sum(w for w, _ in _WEIGHTS) == 100


def completion_percent(profile: CandidateProfile, user: User) -> int:
    return sum(weight for weight, check in _WEIGHTS if check(profile, user))  # type: ignore[operator]


def get_or_create_profile(db: Session, user: User) -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile is None:
        profile = CandidateProfile(
            user_id=user.id,
            experience=[],
            education=[],
            certifications=[],
            projects=[],
            preferred_titles=[],
            preferred_industries=[],
            preferred_countries=[],
            employment_types=[],
            workplace_types=[],
        )
        db.add(profile)
        db.flush()
    return profile


def _skills(db: Session, names: list[str]) -> list[Skill]:
    seen: dict[str, str] = {}
    for name in names:
        seen.setdefault(skill_key(name), name)
    if not seen:
        return []
    existing = {s.slug: s for s in db.scalars(select(Skill).where(Skill.slug.in_(seen)))}
    result = []
    for key, name in seen.items():
        skill = existing.get(key)
        if skill is None:
            skill = Skill(name=name, slug=key)
            db.add(skill)
        result.append(skill)
    db.flush()
    return result


def update_profile(db: Session, profile: CandidateProfile, data: CandidateProfileIn) -> None:
    for field in data.model_fields_set:
        value = getattr(data, field)
        if field == "skills":
            profile.skills = [CandidateSkill(skill=s) for s in _skills(db, value)]
        elif field in ("experience", "education", "certifications", "projects"):
            setattr(profile, field, [entry.model_dump() for entry in value])
        else:
            setattr(profile, field, value)
    db.flush()


def profile_out(profile: CandidateProfile, user: User) -> CandidateProfileOut:
    return CandidateProfileOut(
        full_name=user.full_name,
        email=user.email,
        photo_url=media_url(profile.photo_key),
        completion_percent=completion_percent(profile, user),
        skills=[cs.skill.name for cs in profile.skills],
        **{
            f: getattr(profile, f)
            for f in CandidateProfileOut.model_fields
            if f not in ("full_name", "email", "photo_url", "completion_percent", "skills")
        },
    )
