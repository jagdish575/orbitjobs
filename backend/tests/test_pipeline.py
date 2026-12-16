import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from agents.net import FetchError, FetchResult
from agents.pipeline import discover_source, publish_ready, run_discovery
from ai_engine import FakeProvider
from app.models import AgentConfiguration, Job, JobSource, JobSourceRecord

FIXTURES = Path(__file__).parent / "fixtures" / "sources"
LONG = " We build reliable systems, mentor teammates and ship every week with care and focus." * 3


def greenhouse_payload(n=4, start=1):
    jobs = []
    for i in range(start, start + n):
        jobs.append(
            {
                "id": 5000 + i,
                "title": f"Engineer {i}",
                "company_name": "Pipeline Co",
                "location": {"name": "Berlin, Germany"},
                "updated_at": f"2026-12-{10 + i:02d}T10:00:00Z",
                "absolute_url": f"https://job-boards.greenhouse.io/pipeco/jobs/{5000 + i}",
                "content": f"&lt;p&gt;Role number {i}. {LONG}&lt;/p&gt;",
                "departments": [{"name": "Engineering"}],
            }
        )
    return {"jobs": jobs}


class Feed:
    def __init__(self, payload):
        self.payload = payload

    def __call__(self, url):
        if isinstance(self.payload, Exception):
            raise self.payload
        return copy.deepcopy(self.payload)


def ok_verify(url, **kw):
    return FetchResult(200, url, {}, b"")


@pytest.fixture
def source(db):
    s = JobSource(
        kind="greenhouse",
        identifier="pipeco",
        company_name="Pipeline Co",
        company_website="https://pipeco.example",
        enabled=True,
    )
    db.add(s)
    db.flush()
    return s


def set_target(db, target):
    config = db.get(AgentConfiguration, 1)
    config.daily_target = target
    db.flush()


def count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def run(db, feed, provider=None, **kw):
    return run_discovery(
        db,
        "manual",
        fetch=feed,
        verify_fetch=ok_verify,
        provider=provider or FakeProvider([]),
        **kw,
    )


def test_first_run_publishes_and_second_run_is_idempotent(db, source):
    feed = Feed(greenhouse_payload(4))
    first = run(db, feed)
    assert first.status == "completed"
    assert first.counts["published"] == 4
    assert count(db, Job, Job.status == "active") == 4
    second = run(db, feed)
    assert second.counts["new"] == 0 and second.counts["published"] == 0
    assert count(db, Job) == 4 and count(db, JobSourceRecord) == 4


def test_daily_target_caps_publishing(db, source):
    set_target(db, 3)
    result = run(db, Feed(greenhouse_payload(5)))
    assert result.counts["published"] == 3
    assert count(db, JobSourceRecord, JobSourceRecord.status == "ready") == 2
    assert publish_ready(db, target=3, verify_fetch=ok_verify) == 0  # target already met today


def test_vanished_job_expires(db, source):
    run(db, Feed(greenhouse_payload(3)))
    result = discover_source(db, source, fetch=Feed(greenhouse_payload(2)))
    assert result.expired == 1
    assert count(db, Job, Job.status == "expired") == 1


def test_broken_source_does_not_stop_others(db, source):
    other = JobSource(
        kind="greenhouse", identifier="broken", company_name="Broken", enabled=True, priority=1
    )
    db.add(other)
    db.flush()

    def fetch(url):
        if "broken" in url:
            raise FetchError("http_500")
        return greenhouse_payload(2)

    result = run(db, fetch)
    assert result.counts["sources_failed"] == 1 and result.counts["published"] == 2
    db.refresh(other)
    assert other.last_status == "error" and other.consecutive_failures == 1


@pytest.mark.parametrize("bad", ["html", "empty"])
def test_malformed_payload_marks_source_error(db, source, bad):
    payload = FetchError("bad_json") if bad == "html" else {"unexpected": True}
    result = run(db, Feed(payload))
    assert result.counts["sources_failed"] == 1 and count(db, Job) == 0


def test_short_description_and_unsafe_url_rejected(db, source):
    payload = greenhouse_payload(2)
    payload["jobs"][0]["content"] = "Too short."
    payload["jobs"][1]["absolute_url"] = "javascript:alert(1)"
    result = run(db, Feed(payload))
    reasons = set(db.scalars(select(JobSourceRecord.reject_reason)))
    assert result.counts["rejected"] == 2 and reasons == {"short_description", "unsafe_apply_url"}
    assert count(db, Job) == 0


def test_duplicate_across_sources_recorded_not_published(db, source):
    copy_source = JobSource(
        kind="greenhouse", identifier="pipeco-mirror", company_name="Pipeline Co", enabled=True
    )
    db.add(copy_source)
    db.flush()
    result = run(db, Feed(greenhouse_payload(2)))
    assert result.counts["published"] == 2 and result.counts["duplicates"] == 2
    assert count(db, Job) == 2


def test_ai_failure_does_not_block_publishing(db, source):
    result = run(
        db, Feed(greenhouse_payload(2)), provider=FakeProvider([RuntimeError("down")] * 10)
    )
    assert result.counts["published"] == 2


def test_ai_fills_missing_category(db, source):
    payload = greenhouse_payload(1)
    payload["jobs"][0]["title"] = "Xyzzy Specialist"
    payload["jobs"][0]["departments"] = []
    run(db, Feed(payload), provider=FakeProvider([{"category": "operations", "seniority": "mid"}]))
    job = db.scalar(select(Job))
    assert job.category.slug == "operations"


def test_cancel_mid_run_leaves_no_partial_jobs(db, source):
    calls = {"n": 0}

    def should_continue():
        calls["n"] += 1
        return calls["n"] < 4  # stop after a couple of records

    result = run(db, Feed(greenhouse_payload(6)), should_continue=should_continue)
    assert result.status == "cancelled"
    for record in db.scalars(select(JobSourceRecord)):
        if record.job_id:
            assert db.get(Job, record.job_id) is not None
    assert count(db, Job) <= 6


def test_disabled_source_skipped_unless_forced(db, source):
    source.enabled = False
    db.flush()
    assert run(db, Feed(greenhouse_payload(1))).counts.get("sources_checked", 0) == 0
    forced = run(db, Feed(greenhouse_payload(1)), source_id=source.id, force=True)
    assert forced.counts["sources_checked"] == 1


def test_published_job_fields(db, source):
    run(db, Feed(json.loads((FIXTURES / "greenhouse.json").read_text())))
    job = db.scalar(select(Job).where(Job.external_id == "1001"))
    assert job.status == "active" and job.published_at is not None
    assert job.company.name == "Fixture Co"
    assert job.country == "DE" and job.salary_currency == "EUR" and job.experience_min == 5
    assert job.seniority == "senior" and job.category.slug == "software-development"
    assert job.canonical_url == "https://job-boards.greenhouse.io/fixture/jobs/1001"
    assert job.source_id == source.id


def test_a_crashing_apply_check_does_not_stop_publishing(db, source):
    def verify(url, **kw):
        if url.endswith("/5001"):
            raise ValueError("Invalid IPv6 URL")
        return FetchResult(200, url, {}, b"")

    result = run_discovery(
        db,
        "manual",
        fetch=Feed(greenhouse_payload(3)),
        verify_fetch=verify,
        provider=FakeProvider([]),
    )
    assert result.status == "completed" and result.counts["published"] == 2


def test_unpublished_job_that_vanishes_is_expired_not_published(db, source):
    set_target(db, 1)
    run(db, Feed(greenhouse_payload(3)))  # publishes the newest (5003); 5001 and 5002 wait
    result = discover_source(db, source, fetch=Feed(greenhouse_payload(1, start=3)))
    assert result.expired == 2
    assert count(db, Job, Job.status == "expired") == 2
    assert count(db, JobSourceRecord, JobSourceRecord.status == "ready") == 0
    set_target(db, 10)
    assert publish_ready(db, target=10, verify_fetch=ok_verify) == 0


def test_empty_feed_does_not_expire_a_source(db, source):
    run(db, Feed(greenhouse_payload(3)))
    result = discover_source(db, source, fetch=Feed({"jobs": []}))
    assert result.expired == 0 and result.error
    assert count(db, Job, Job.status == "active") == 3
    assert source.last_status == "error"


def test_feed_whose_items_no_longer_parse_is_a_source_error(db, source):
    run(db, Feed(greenhouse_payload(3)))
    broken = greenhouse_payload(3)
    for item in broken["jobs"]:
        del item["absolute_url"]  # the ATS renamed a field
    result = discover_source(db, source, fetch=Feed(broken))
    assert result.expired == 0 and result.error
    assert count(db, Job, Job.status == "active") == 3


def test_record_rejected_at_publish_is_reprocessed_when_it_changes(db, source):
    def verify(url, **kw):
        return FetchResult(404 if url.endswith("/5001") else 200, url, {}, b"")

    run_discovery(
        db,
        "manual",
        fetch=Feed(greenhouse_payload(2)),
        verify_fetch=verify,
        provider=FakeProvider([]),
    )
    record = db.scalar(select(JobSourceRecord).where(JobSourceRecord.external_id == "5001"))
    assert record.status == "rejected" and record.reject_reason == "apply_url_gone"
    changed = greenhouse_payload(2)
    changed["jobs"][0]["content"] += " Updated."
    second = run(db, Feed(changed))
    db.refresh(record)
    assert record.status == "published" and second.counts["published"] == 1
    assert count(db, Job, Job.status == "active") == 2


def test_discovered_jobs_never_attach_to_an_unverified_employer_company(db, source):
    from app.models import Company, User

    impostor = User(email="impostor@example.com", password_hash="x", full_name="Not Them")
    db.add(impostor)
    db.flush()
    fake = Company(
        name="Pipeline Co",
        slug="pipeline-co-fake",
        website="https://phish.example",
        verification_status="pending",
        created_by=impostor.id,
    )
    db.add(fake)
    db.flush()
    run(db, Feed(greenhouse_payload(2)))
    jobs = db.scalars(select(Job)).all()
    assert len(jobs) == 2 and all(j.company_id != fake.id for j in jobs)
    assert len({j.company_id for j in jobs}) == 1
    run(db, Feed(greenhouse_payload(2, start=3)))  # later runs pick the same company row
    assert len({j.company_id for j in db.scalars(select(Job))}) == 1
