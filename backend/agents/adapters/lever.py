from agents.adapters.base import Adapter, AdapterError, parse_time
from agents.normalize import html_to_text, parse_employment, parse_workplace
from agents.types import RawJob

_INTERVAL = {"per-year-salary": "year", "per-month-salary": "month", "per-hour-wage": "hour"}


class LeverAdapter(Adapter):
    kind = "lever"

    def feed_url(self, identifier: str) -> str:
        return f"https://api.lever.co/v0/postings/{identifier}?mode=json"

    def items(self, payload):
        if not isinstance(payload, list):
            raise AdapterError("expected a list of postings")
        return payload

    def to_raw(self, item, source):
        categories = item.get("categories") or {}
        sections = [item.get("descriptionPlain") or html_to_text(item.get("description"))]
        for block in item.get("lists") or []:
            sections.append(
                f"{block.get('text', '')}\n{html_to_text('<ul>' + (block.get('content') or '') + '</ul>')}"
            )
        sections.append(item.get("additionalPlain") or html_to_text(item.get("additional")))
        salary = item.get("salaryRange") or {}
        job = RawJob(
            external_id=str(item["id"]),
            title=str(item["text"]).strip(),
            company_name=source.company_name,
            apply_url=item.get("applyUrl") or item.get("hostedUrl"),
            source_url=item.get("hostedUrl"),
            description_text="\n\n".join(s.strip() for s in sections if s and s.strip()),
            location_text=categories.get("location"),
            country=(item.get("country") or None),
            workplace_type=parse_workplace(item.get("workplaceType")),
            employment_type=parse_employment(categories.get("commitment")),
            posted_at=parse_time(item.get("createdAt")),
            department=categories.get("team"),
        )
        if salary.get("min") or salary.get("max"):
            job.salary_min = int(salary.get("min") or salary.get("max"))
            job.salary_max = int(salary.get("max") or salary.get("min"))
            job.salary_currency = salary.get("currency")
            job.salary_period = _INTERVAL.get(salary.get("interval"), "year")
        return self.finish(job)
