import uuid
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.core.text import clean_line
from app.schemas.common import Blank, Country, Currency

MIN_DESCRIPTION = 120


def _line(v: str | None) -> str | None:
    return clean_line(v) if v else v


def _text(v: str) -> str:
    # Keep line breaks, drop other control characters.
    return "".join(c for c in v if c in "\n\t" or ord(c) >= 32).strip()


def _apply_url(v: str) -> str:
    v = v.strip()
    try:
        parts = urlsplit(v)
        ok = parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        ok = False
    if not ok:
        raise ValueError("Enter the full application link, starting with https://")
    return v


Line = Annotated[str | None, Blank, AfterValidator(_line)]


class JobIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, AfterValidator(clean_line)] = Field(min_length=3, max_length=200)
    description: Annotated[str, AfterValidator(_text)] = Field(max_length=20_000)
    location_text: Line = Field(default=None, max_length=200)
    country: Country = None
    city: Line = Field(default=None, max_length=120)
    workplace_type: Literal["onsite", "hybrid", "remote"]
    employment_type: Literal["full_time", "part_time", "contract", "internship", "temporary"]
    experience_min: int | None = Field(default=None, ge=0, le=60)
    experience_max: int | None = Field(default=None, ge=0, le=60)
    salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_max: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_currency: Currency = None
    salary_period: Literal["year", "month", "hour"] | None = None
    application_url: Annotated[str, AfterValidator(_apply_url)] = Field(max_length=2000)
    category: str | None = Field(default=None, max_length=80)
    expires_in_days: int = Field(default=60, ge=7, le=90)

    @model_validator(mode="after")
    def _consistent(self) -> "JobIn":
        if len(self.description) < MIN_DESCRIPTION:
            raise ValueError(f"Write a description of at least {MIN_DESCRIPTION} characters.")
        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_min > self.experience_max
        ):
            raise ValueError("Minimum experience is more than the maximum.")
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValueError("Minimum salary is more than the maximum.")
        if (self.salary_min is not None or self.salary_max is not None) and not (
            self.salary_currency and self.salary_period
        ):
            raise ValueError("A salary needs a currency and a period.")
        if not self.location_text and not self.country and self.workplace_type != "remote":
            raise ValueError("Add a location or a country.")
        return self


class EmployerJobOut(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    status: str
    review_reason: str | None
    description: str | None
    location_text: str | None
    country: str | None
    city: str | None
    workplace_type: str | None
    employment_type: str | None
    experience_min: int | None
    experience_max: int | None
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    salary_period: str | None
    application_url: str | None
    category: str | None
    skills: list[str]
    created_at: datetime
    published_at: datetime | None
    expires_at: datetime | None


class EmployerJobPage(BaseModel):
    items: list[EmployerJobOut]
    total: int
    page: int
    page_size: int
