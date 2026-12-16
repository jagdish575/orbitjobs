import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import (
    Country,
    CountryCode,
    Currency,
    GitHubUrl,
    LinkedInUrl,
    OptionalUrl,
    long_text,
    short_text,
)

EmploymentTypeName = Literal["full_time", "part_time", "contract", "internship", "temporary"]
WorkplaceTypeName = Literal["onsite", "hybrid", "remote"]
Availability = Literal["immediately", "2_weeks", "1_month", "3_months", "not_looking"]
YEAR_MONTH = re.compile(r"^(19|20)\d{2}-(0[1-9]|1[0-2])$")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExperienceEntry(_Strict):
    title: str = Field(min_length=1, max_length=160)
    company: str = Field(min_length=1, max_length=160)
    location: short_text(160) = None
    start: str | None = None
    end: str | None = None
    current: bool = False
    description: long_text(2000) = None

    @field_validator("start", "end")
    @classmethod
    def _ym(cls, v: str | None) -> str | None:
        if v and not YEAR_MONTH.match(v):
            raise ValueError("Use YYYY-MM.")
        return v or None


class EducationEntry(_Strict):
    institution: str = Field(min_length=1, max_length=200)
    degree: short_text(160) = None
    field: short_text(160) = None
    start_year: int | None = Field(default=None, ge=1940, le=2100)
    end_year: int | None = Field(default=None, ge=1940, le=2100)


class CertificationEntry(_Strict):
    name: str = Field(min_length=1, max_length=200)
    issuer: short_text(160) = None
    year: int | None = Field(default=None, ge=1940, le=2100)
    url: OptionalUrl = None


class ProjectEntry(_Strict):
    name: str = Field(min_length=1, max_length=200)
    description: long_text(1000) = None
    url: OptionalUrl = None


class CandidateProfileIn(_Strict):
    """Partial update: only fields present in the request body are changed."""

    headline: short_text(200) = None
    phone: str | None = Field(default=None, max_length=40, pattern=r"^\+?[0-9 ()\-.]{5,40}$")
    country: Country = None
    city: short_text(120) = None
    current_title: short_text(160) = None
    years_experience: int | None = Field(default=None, ge=0, le=60)
    summary: long_text(3000) = None
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=30)
    education: list[EducationEntry] = Field(default_factory=list, max_length=20)
    certifications: list[CertificationEntry] = Field(default_factory=list, max_length=30)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=50)
    portfolio_url: OptionalUrl = None
    linkedin_url: LinkedInUrl = None
    github_url: GitHubUrl = None
    preferred_titles: list[str] = Field(default_factory=list, max_length=10)
    preferred_industries: list[str] = Field(default_factory=list, max_length=10)
    preferred_countries: list[CountryCode] = Field(default_factory=list, max_length=20)
    preferred_salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    preferred_salary_currency: Currency = None
    preferred_salary_period: Literal["year", "month", "hour"] | None = None
    employment_types: list[EmploymentTypeName] = Field(default_factory=list, max_length=5)
    workplace_types: list[WorkplaceTypeName] = Field(default_factory=list, max_length=3)
    availability: Availability | None = None

    @field_validator("skills", "preferred_titles", "preferred_industries")
    @classmethod
    def _tags(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(v.split()) for v in values]
        if any(len(v) > 60 for v in cleaned):
            raise ValueError("Each entry must be 60 characters or fewer.")
        return [v for v in cleaned if v]


class CandidateProfileOut(BaseModel):
    full_name: str
    email: str
    photo_url: str | None
    completion_percent: int
    headline: str | None
    phone: str | None
    country: str | None
    city: str | None
    current_title: str | None
    years_experience: int | None
    summary: str | None
    experience: list[dict]
    education: list[dict]
    certifications: list[dict]
    projects: list[dict]
    skills: list[str]
    portfolio_url: str | None
    linkedin_url: str | None
    github_url: str | None
    preferred_titles: list[str]
    preferred_industries: list[str]
    preferred_countries: list[str]
    preferred_salary_min: int | None
    preferred_salary_currency: str | None
    preferred_salary_period: str | None
    employment_types: list[str]
    workplace_types: list[str]
    availability: str | None
