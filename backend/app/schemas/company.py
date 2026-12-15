from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.text import clean_line
from app.schemas.common import Country, OptionalUrl, long_text, short_text


class EmployerProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str = Field(min_length=1, max_length=200)
    company_email: EmailStr
    company_website: OptionalUrl = None
    industry: short_text(120) = None
    country: Country = None
    city: short_text(120) = None
    recruiter_name: str = Field(min_length=1, max_length=160)
    recruiter_title: short_text(160) = None
    description: long_text(5000) = None

    @field_validator("company_name", "recruiter_name")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = clean_line(v)
        if not v:
            raise ValueError("Required.")
        return v

    @field_validator("company_email", mode="before")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v


class CompanyOut(BaseModel):
    name: str
    slug: str
    website: str | None
    industry: str | None
    country: str | None
    city: str | None
    description: str | None
    logo_url: str | None
    verification_status: str


class EmployerProfileOut(BaseModel):
    recruiter_name: str
    recruiter_title: str | None
    company_email: str
    email_domain_matches: bool
    company: CompanyOut
