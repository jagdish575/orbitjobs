import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IDENTIFIER = (
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$"  # goes into feed URLs: no slashes, queries or dots-only
)


class AgentSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_target: int | None = Field(default=None, ge=1, le=5000)
    discovery_interval_minutes: int | None = Field(default=None, ge=15, le=1440)
    verify_interval_minutes: int | None = Field(default=None, ge=60, le=10080)
    ai_daily_token_budget: int | None = Field(default=None, ge=0, le=10_000_000)


class AgentConfigOut(BaseModel):
    state: str
    daily_target: int
    discovery_interval_minutes: int
    verify_interval_minutes: int
    ai_daily_token_budget: int
    updated_at: datetime


class RunIn(BaseModel):
    source_id: uuid.UUID | None = None


class ReprocessIn(BaseModel):
    record_ids: list[uuid.UUID] | None = Field(default=None, max_length=1000)
    status: Literal["rejected", "failed", "duplicate"] | None = None


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["greenhouse", "lever", "ashby", "remoteok"]
    identifier: str = Field(pattern=IDENTIFIER)
    company_name: str = Field(min_length=1, max_length=200)
    company_website: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    terms_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    priority: int = Field(default=100, ge=1, le=1000)


class SourcePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=1000)
    min_interval_s: int | None = Field(default=None, ge=1, le=3600)


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    identifier: str
    company_name: str
    company_website: str | None
    enabled: bool
    priority: int
    terms_url: str | None
    attribution_required: bool
    last_checked_at: datetime | None
    last_status: str | None
    last_error: str | None
    consecutive_failures: int
    jobs_seen_last: int


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trigger: str
    source_id: uuid.UUID | None
    status: str
    started_at: datetime
    finished_at: datetime | None
    counts: dict
    error: str | None


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_id: uuid.UUID
    external_id: str
    status: str
    job_id: uuid.UUID | None
    reject_reason: str | None
    error: str | None
    attempts: int
    fetched_at: datetime
    last_seen_at: datetime
    title: str | None = None
