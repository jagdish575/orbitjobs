import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import Country, Currency


class JobSearchParams(BaseModel):
    q: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    country: Country = None
    company: str | None = Field(default=None, max_length=220)
    skill: str | None = Field(default=None, max_length=60)
    workplace: Literal["onsite", "hybrid", "remote"] | None = None
    employment: Literal["full_time", "part_time", "contract", "internship", "temporary"] | None = (
        None
    )
    exp_min: int | None = Field(default=None, ge=0, le=60)
    exp_max: int | None = Field(default=None, ge=0, le=60)
    salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_currency: Currency = None
    posted_within: int | None = None
    category: str | None = Field(default=None, max_length=80)
    sort: Literal["relevance", "newest", "salary"] = "relevance"
    page: int = Field(default=1, ge=1, le=500)
    page_size: int = Field(default=20, ge=1, le=50)

    @field_validator("posted_within")
    @classmethod
    def _window(cls, v: int | None) -> int | None:
        if v is not None and v not in (1, 7, 30):
            raise ValueError("posted_within must be 1, 7 or 30")
        return v

    @model_validator(mode="after")
    def _salary_needs_currency(self) -> "JobSearchParams":
        if self.salary_min is not None and self.salary_currency is None:
            raise ValueError("salary_min requires salary_currency")
        return self


class Salary(BaseModel):
    min: int | None
    max: int | None
    currency: str | None
    period: str | None


class CompanyRef(BaseModel):
    name: str
    slug: str
    logo_url: str | None


class JobCard(BaseModel):
    slug: str
    title: str
    company: CompanyRef
    location_text: str | None
    country: str | None
    workplace_type: str | None
    employment_type: str | None
    salary: Salary | None
    posted_at: datetime | None
    skills: list[str]


class JobDetail(JobCard):
    id: uuid.UUID
    description: str | None
    description_lang: str | None
    experience_min: int | None
    experience_max: int | None
    seniority: str | None
    category: str | None
    source_domain: str | None
    application_domain: str | None
    first_discovered_at: datetime
    last_verified_at: datetime | None
    status: str


class JobPage(BaseModel):
    items: list[JobCard]
    total: int
    page: int
    page_size: int


class CompanyCard(BaseModel):
    name: str
    slug: str
    logo_url: str | None
    industry: str | None
    country: str | None
    city: str | None
    verification_status: str
    active_jobs: int


class CompanyPage(BaseModel):
    items: list[CompanyCard]
    total: int
    page: int
    page_size: int


class CompanyDetail(BaseModel):
    company: CompanyCard
    website: str | None
    description: str | None
    jobs: list[JobCard]


class CategoryOut(BaseModel):
    slug: str
    name_key: str
    active_jobs: int


class StatsOut(BaseModel):
    active_jobs: int
    companies: int
    countries: int
    jobs_added_7d: int
