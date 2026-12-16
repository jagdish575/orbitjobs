import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from agents.net import fetch_json
from agents.normalize import guess_country, html_to_text, parse_salary, parse_workplace
from agents.types import RawJob

log = logging.getLogger(__name__)
Fetch = Callable[[str], Any]


class AdapterError(Exception):
    """The source answered with something that isn't the documented shape."""


def parse_time(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            seconds = value / 1000 if value > 10_000_000_000 else value
            return datetime.fromtimestamp(seconds, tz=UTC)
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except (ValueError, OverflowError, OSError):
        return None


class Adapter:
    kind = ""

    def feed_url(self, identifier: str) -> str:
        raise NotImplementedError

    def items(self, payload: Any) -> list[dict]:
        raise NotImplementedError

    def to_raw(self, item: dict, source) -> RawJob:
        raise NotImplementedError

    def parse(self, payload: Any, source) -> list[RawJob]:
        """Skip the odd malformed item, but treat a feed where most items no longer parse as a
        changed format: an error for the source, so its open jobs are not expired by mistake."""
        jobs = []
        items = self.items(payload)
        skipped = 0
        for item in items:
            try:
                job = self.to_raw(item, source)
            except (KeyError, TypeError, ValueError, AttributeError) as err:
                skipped += 1
                log.info(
                    "skipping malformed item",
                    extra={"context": {"kind": self.kind, "error": str(err)}},
                )
                continue
            if job is not None and job.title.strip():
                jobs.append(job)
        if items and skipped * 2 > len(items):
            raise AdapterError(f"{skipped} of {len(items)} items could not be read")
        return jobs

    def fetch(self, source, fetch: Fetch = fetch_json) -> list[RawJob]:
        return self.parse(fetch(self.feed_url(source.identifier)), source)

    @staticmethod
    def finish(job: RawJob, extra_text: str = "") -> RawJob:
        """Fill fields derivable from text when the source didn't give them."""
        if not job.description_text:
            job.description_text = html_to_text(job.description_html)
        if job.country is None:
            job.country = guess_country(job.location_text)
        if job.workplace_type is None:
            job.workplace_type = parse_workplace(
                f"{job.location_text or ''} {job.title}", job.flags
            )
        if job.salary_min is None:
            salary = parse_salary(f"{extra_text}\n{job.description_text}")
            if salary:
                job.salary_min, job.salary_max, job.salary_currency, job.salary_period = salary
        return job
