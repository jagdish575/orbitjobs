from agents.adapters.base import Adapter, AdapterError, parse_time
from agents.types import RawJob


class GreenhouseAdapter(Adapter):
    kind = "greenhouse"

    def feed_url(self, identifier: str) -> str:
        return f"https://boards-api.greenhouse.io/v1/boards/{identifier}/jobs?content=true"

    def items(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise AdapterError("expected {'jobs': [...]}")
        return payload["jobs"]

    def to_raw(self, item, source):
        departments = item.get("departments") or []
        job = RawJob(
            external_id=str(int(item["id"])),
            title=str(item["title"]).strip(),
            company_name=item.get("company_name") or source.company_name,
            apply_url=item["absolute_url"],
            source_url=item["absolute_url"],
            description_html=item.get("content") or "",
            location_text=(item.get("location") or {}).get("name"),
            posted_at=parse_time(item.get("first_published") or item.get("updated_at")),
            department=departments[0]["name"] if departments else None,
            raw_language=item.get("language"),
        )
        return self.finish(job)
