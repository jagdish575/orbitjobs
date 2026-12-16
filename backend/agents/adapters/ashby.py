from agents.adapters.base import Adapter, AdapterError, parse_time
from agents.normalize import parse_employment, parse_salary, parse_workplace
from agents.types import RawJob


class AshbyAdapter(Adapter):
    kind = "ashby"

    def feed_url(self, identifier: str) -> str:
        return (
            f"https://api.ashbyhq.com/posting-api/job-board/{identifier}?includeCompensation=true"
        )

    def items(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise AdapterError("expected {'jobs': [...]}")
        return payload["jobs"]

    def to_raw(self, item, source):
        if item.get("isListed") is False:
            return None
        job = RawJob(
            external_id=str(item["id"]),
            title=str(item["title"]).strip(),
            company_name=source.company_name,
            apply_url=item.get("applyUrl") or item.get("jobUrl"),
            source_url=item.get("jobUrl"),
            description_html=item.get("descriptionHtml") or "",
            description_text=item.get("descriptionPlain") or "",
            location_text=item.get("location"),
            workplace_type=parse_workplace(item.get("workplaceType"))
            or ("remote" if item.get("isRemote") else None),
            employment_type=parse_employment(item.get("employmentType")),
            posted_at=parse_time(item.get("publishedAt")),
            department=item.get("department"),
        )
        summary = (item.get("compensation") or {}).get("scrapeableCompensationSalarySummary")
        salary = parse_salary(summary)
        if salary:
            job.salary_min, job.salary_max, job.salary_currency, job.salary_period = salary
        return self.finish(job)
