import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

APPLYABLE = (
    "full_name",
    "phone",
    "country",
    "city",
    "current_title",
    "years_experience",
    "summary",
    "linkedin_url",
    "github_url",
    "portfolio_url",
    "experience",
    "education",
    "certifications",
    "projects",
    "skills",
)
LIST_FIELDS = ("experience", "education", "certifications", "projects", "skills")


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_name: str
    mime: str
    size_bytes: int
    scan_status: Literal["clean", "skipped"]
    is_primary: bool
    created_at: datetime
    review_pending: bool = False


class ExtractionOut(BaseModel):
    resume_id: uuid.UUID
    status: str
    fields: dict[str, Any]
    sources: dict[str, str]
    ai_used: bool
    ai_unavailable: bool
    scan_status: str
    current: dict[str, Any]


class UploadOut(BaseModel):
    resume: ResumeOut
    extraction: ExtractionOut


class ResumePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_primary: Literal[True]


class ApplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: dict[str, Any] = Field(default_factory=dict)
    lists: dict[
        Literal["experience", "education", "certifications", "projects", "skills"],
        Literal["add", "replace"],
    ] = Field(default_factory=dict)
