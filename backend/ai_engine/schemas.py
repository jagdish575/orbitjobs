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
