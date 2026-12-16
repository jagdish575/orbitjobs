import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agents.adapters import ADAPTERS, AdapterError
from app.models import JobSource

FIXTURES = Path(__file__).parent / "fixtures" / "sources"


def load(kind):
    return json.loads((FIXTURES / f"{kind}.json").read_text())


def source(kind, identifier="fixture"):
    return JobSource(kind=kind, identifier=identifier, company_name="Fixture Co")


def test_feed_urls():
    assert (
        ADAPTERS["greenhouse"].feed_url("acme")
        == "https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"
    )
    assert ADAPTERS["lever"].feed_url("acme") == "https://api.lever.co/v0/postings/acme?mode=json"
    assert (
        ADAPTERS["ashby"].feed_url("acme")
        == "https://api.ashbyhq.com/posting-api/job-board/acme?includeCompensation=true"
    )
    assert ADAPTERS["remoteok"].feed_url("") == "https://remoteok.com/api"


def test_greenhouse_parse():
    jobs = ADAPTERS["greenhouse"].parse(load("greenhouse"), source("greenhouse"))
    assert [j.external_id for j in jobs] == ["1001", "1002"]  # malformed item skipped
    first = jobs[0]
    assert first.title == "Senior Backend Engineer"
    assert first.company_name == "Fixture Co"
    assert first.description_text.startswith("We build APIs in Python.")
    assert "• 5+ years of experience" in first.description_text
    assert first.country == "DE"
    assert first.apply_url == "https://job-boards.greenhouse.io/fixture/jobs/1001?gh_src=abc"
    assert first.posted_at == datetime(2026, 12, 9, 0, 3, 42, tzinfo=UTC)
    assert (first.salary_min, first.salary_max, first.salary_currency, first.salary_period) == (
        70000,
        90000,
        "EUR",
        "year",
    )
    assert first.department == "Engineering"
    assert jobs[1].workplace_type == "remote" and jobs[1].country == "US"


def test_lever_parse():
    jobs = ADAPTERS["lever"].parse(load("lever"), source("lever"))
    analyst, designer = jobs
    assert analyst.title == "Data Analyst" and analyst.country == "SG"
    assert analyst.employment_type == "full_time" and analyst.workplace_type == "hybrid"
    assert (
        analyst.apply_url.endswith("/apply")
        and analyst.source_url == "https://jobs.lever.co/fixture/aaa-111"
    )
    assert "3-5 years experience" in analyst.description_text
    assert (
        analyst.salary_min,
        analyst.salary_max,
        analyst.salary_currency,
        analyst.salary_period,
    ) == (80000, 100000, "SGD", "year")
    assert analyst.posted_at is not None and analyst.posted_at.year == 2026
    assert designer.employment_type == "contract" and designer.workplace_type == "remote"


def test_ashby_parse_skips_unlisted_and_prefers_workplace_type():
    jobs = ADAPTERS["ashby"].parse(load("ashby"), source("ashby"))
    assert [j.external_id for j in jobs] == ["c3a1"]
    pm = jobs[0]
    assert (
        pm.workplace_type == "hybrid" and pm.employment_type == "full_time" and pm.country == "US"
    )
    assert (pm.salary_min, pm.salary_max, pm.salary_currency) == (211400, 290600, "USD")
    assert pm.company_name == "Fixture Co"


def test_remoteok_parse_skips_legal_and_flags_attribution():
    jobs = ADAPTERS["remoteok"].parse(load("remoteok"), source("remoteok", ""))
    assert len(jobs) == 1
    job = jobs[0]
    assert job.company_name == "Fixture Remote" and job.title == "Go Developer"
    assert job.salary_min is None  # zeros mean "not published"
    assert job.flags["attribution_required"] is True
    assert job.source_url == "https://remoteok.com/remote-jobs/777"


@pytest.mark.parametrize(
    "kind,payload", [("greenhouse", []), ("lever", {"jobs": []}), ("ashby", [1, 2])]
)
def test_unexpected_shape_raises(kind, payload):
    with pytest.raises(AdapterError):
        ADAPTERS[kind].parse(payload, source(kind))


def test_fetch_uses_feed_url():
    seen = []

    def fake_fetch(url):
        seen.append(url)
        return load("greenhouse")

    jobs = ADAPTERS["greenhouse"].fetch(source("greenhouse", "acme"), fetch=fake_fetch)
    assert (
        seen == ["https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"]
        and len(jobs) == 2
    )
