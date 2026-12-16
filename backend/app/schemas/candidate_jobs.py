import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.job import JobCard

ApplicationStatus = Literal["applied", "interviewing", "offer", "rejected", "withdrawn"]


class CandidateJobCard(JobCard):
    open: bool


class SavedItem(CandidateJobCard):
    saved_at: datetime


class ViewItem(CandidateJobCard):
    viewed_at: datetime


class ApplicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus
    notes: str | None = Field(default=None, max_length=2000)


class ApplicationOut(BaseModel):
    id: uuid.UUID
    status: ApplicationStatus
    notes: str | None
    applied_at: datetime
    updated_at: datetime
    job: CandidateJobCard


class Items[T](BaseModel):
    items: list[T]


class Summary(BaseModel):
    saved: int
    applications_by_status: dict[str, int]
    recent_views: list[ViewItem]
    has_resume: bool
