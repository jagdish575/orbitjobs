from agents.adapters.base import Adapter, AdapterError, parse_time
from agents.types import RawJob


class RemoteOkAdapter(Adapter):
    """RemoteOK terms: every listing must link back (followed link) and credit "Remote OK"."""

    kind = "remoteok"

    def feed_url(self, identifier: str) -> str:
        return "https://remoteok.com/api"

    def items(self, payload):
        if not isinstance(payload, list):
            raise AdapterError("expected a list")
        return [item for item in payload if isinstance(item, dict) and "legal" not in item]

    def to_raw(self, item, source):
        job = RawJob(
            external_id=str(item["id"]),
            title=str(item["position"]).strip(),
            company_name=str(item["company"]).strip(),
            apply_url=item.get("apply_url") or item.get("url"),
            source_url=item.get("url"),
            description_html=item.get("description") or "",
            location_text=item.get("location") or "Remote",
            workplace_type="remote",
            posted_at=parse_time(item.get("epoch") or item.get("date")),
            flags={"attribution_required": True},
        )
        if item.get("salary_min") and item.get("salary_max"):
            job.salary_min, job.salary_max = int(item["salary_min"]), int(item["salary_max"])
            job.salary_currency, job.salary_period = "USD", "year"
        return self.finish(job)
