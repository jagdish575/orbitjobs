from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class RawJob:
    """One job as read from a source, normalised to common fields. Unknown values stay None."""

    external_id: str
    title: str
    company_name: str
    apply_url: str | None
    source_url: str | None
    description_html: str = ""
    description_text: str = ""
    location_text: str | None = None
    country: str | None = None
    workplace_type: str | None = None
    employment_type: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    posted_at: datetime | None = None
    department: str | None = None
    raw_language: str | None = None
    flags: dict[str, bool] = field(default_factory=dict)
