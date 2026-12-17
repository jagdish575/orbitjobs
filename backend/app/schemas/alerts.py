import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.job import JobSearchParams

Frequency = Literal["instant", "daily", "weekly", "off"]
PAGING = {"page", "page_size", "sort"}


def clean_query(value: dict[str, Any]) -> dict[str, Any]:
    """An alert stores search filters only: paging and sort are dropped, unknown keys refused,
    values checked by the same rules as the job search itself."""
    if not isinstance(value, dict):
        raise ValueError("query must be an object")
    allowed = set(JobSearchParams.model_fields) - PAGING
    unknown = set(value) - allowed - PAGING
    if unknown:
        raise ValueError(f"unknown filters: {', '.join(sorted(unknown))}")
    filters = {k: v for k, v in value.items() if k in allowed and v not in (None, "")}
    params = JobSearchParams.model_validate(filters)
    return params.model_dump(mode="json", include=set(filters))


class AlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    query: dict[str, Any] = Field(default_factory=dict)
    frequency: Frequency | None = None
    min_match: int | None = Field(default=None, ge=0, le=100)

    @field_validator("query")
    @classmethod
    def _query(cls, v):
        return clean_query(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return clean_name(v)


def clean_name(value: str | None) -> str | None:
    if value is None:
        return None
    if any(not ch.isprintable() for ch in value):
        raise ValueError("Use letters, numbers and punctuation only.")
    value = " ".join(value.split())
    if not value:
        raise ValueError("Give the alert a name.")
    return value


class AlertPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=80)
    query: dict[str, Any] | None = None
    frequency: Frequency | None = None
    min_match: int | None = Field(default=None, ge=0, le=100)

    @field_validator("query")
    @classmethod
    def _query(cls, v):
        return None if v is None else clean_query(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return clean_name(v)


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    query: dict[str, Any]
    frequency: Frequency
    min_match: int | None
    last_run_at: datetime | None
    created_at: datetime


class AlertList(BaseModel):
    items: list[AlertOut]


class PreferencesIO(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    digest: Literal["off", "daily", "weekly"] = "off"
    reminders: bool = False
    alert_default: Literal["instant", "daily", "weekly"] = "daily"


class PreferencesPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    digest: Literal["off", "daily", "weekly"] | None = None
    reminders: bool | None = None
    alert_default: Literal["instant", "daily", "weekly"] | None = None
