"""Every LLM answer is validated against these models. Invalid output is dropped, never trusted."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

Category = Literal[
    "software-development",
    "ai-machine-learning",
    "data-science",
    "it-infrastructure",
    "cybersecurity",
    "product-management",
    "design",
    "finance",
    "banking",
    "accounting",
    "marketing",
    "sales",
    "customer-support",
    "healthcare",
    "education",
    "engineering",
    "manufacturing",
    "hospitality",
    "retail",
    "logistics",
    "human-resources",
    "legal",
    "operations",
    "government",
    "other",
]


class JobFacts(BaseModel):
    model_config = ConfigDict(extra="ignore")

    experience_min: int | None = Field(default=None, ge=0, le=40)
    experience_max: int | None = Field(default=None, ge=0, le=50)
    seniority: (
        Literal["intern", "junior", "mid", "senior", "lead", "principal", "executive"] | None
    ) = None
    employment_type: (
        Literal["full_time", "part_time", "contract", "internship", "temporary"] | None
    ) = None
    workplace_type: Literal["onsite", "hybrid", "remote"] | None = None
    category: Category | None = None

    @classmethod
    def lenient(cls, data: dict) -> "JobFacts":
        """Validate field by field: one bad field doesn't discard the good ones."""
        if not isinstance(data, dict):
            return cls()
        kept = {}
        for name in cls.model_fields:
            if name in data:
                try:
                    cls.model_validate({name: data[name]})
                    kept[name] = data[name]
                except ValidationError:
                    continue
        facts = cls.model_validate(kept)
        if (
            facts.experience_min is not None
            and facts.experience_max is not None
            and facts.experience_max < facts.experience_min
        ):
            facts.experience_max = None
        return facts


class ResumeFacts(BaseModel):
    """What the model may suggest from a resume. List items are checked one by one against the
    profile's own entry schemas, so one bad entry never discards the good ones."""

    model_config = ConfigDict(extra="ignore")

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=40, pattern=r"^\+?[0-9 ()\-.]{5,40}$")
    location_text: str | None = Field(default=None, min_length=1, max_length=160)
    current_title: str | None = Field(default=None, min_length=1, max_length=160)
    summary: str | None = Field(default=None, min_length=1, max_length=3000)
    years_experience: int | None = Field(default=None, ge=0, le=60)
    experience: list[dict] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)
    certifications: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)

    @classmethod
    def lenient(cls, data: dict) -> "ResumeFacts":
        from app.schemas.profile import (
            CertificationEntry,
            EducationEntry,
            ExperienceEntry,
            ProjectEntry,
        )

        if not isinstance(data, dict):
            return cls()
        entry_models = {
            "experience": (ExperienceEntry, 30),
            "education": (EducationEntry, 20),
            "certifications": (CertificationEntry, 30),
            "projects": (ProjectEntry, 20),
        }
        kept: dict = {}
        for name in cls.model_fields:
            value = data.get(name)
            if value is None:
                continue
            if name in entry_models:
                model, limit = entry_models[name]
                items = []
                for item in value if isinstance(value, list) else []:
                    try:
                        items.append(model.model_validate(item).model_dump())
                    except (ValidationError, TypeError):
                        continue
                kept[name] = items[:limit]
            elif name == "skills":
                kept[name] = [
                    " ".join(s.split())
                    for s in (value if isinstance(value, list) else [])
                    if isinstance(s, str) and 1 < len(s.strip()) <= 60
                ][:50]
            else:
                try:
                    cls.model_validate({name: value})
                    kept[name] = value
                except ValidationError:
                    continue
        return cls.model_validate(kept)
