import pytest

from agents.normalize import (
    canonical_url,
    content_hash,
    guess_country,
    html_to_text,
    parse_employment,
    parse_experience,
    parse_salary,
    parse_workplace,
)


def test_canonical_url_strips_tracking_and_normalises():
    a = canonical_url("https://WWW.Boards.greenhouse.io/acme/jobs/1?gh_src=x&utm_source=y#apply")
    b = canonical_url("https://boards.greenhouse.io/acme/jobs/1/")
    assert a == b == "https://boards.greenhouse.io/acme/jobs/1"


def test_canonical_url_keeps_meaningful_params_sorted():
    assert (
        canonical_url("https://x.io/job?id=5&lang=en&utm_medium=z")
        == "https://x.io/job?id=5&lang=en"
    )
    assert canonical_url("https://x.io/job?lang=en&id=5") == "https://x.io/job?id=5&lang=en"


def test_canonical_url_root():
    assert canonical_url("https://x.io/") == "https://x.io/"


def test_content_hash_ignores_case_whitespace_and_html():
    a = content_hash("Acme", "Backend  Engineer", "Berlin", "Build <b>APIs</b>.")
    b = content_hash("ACME", "backend engineer", "berlin", "Build APIs.")
    assert a == b
    assert a != content_hash("Acme", "Backend Engineer", "Austin", "Build APIs.")


def test_html_to_text_handles_double_encoding_and_blocks():
    assert html_to_text("&lt;p&gt;Hi&lt;/p&gt;&lt;p&gt;There&lt;/p&gt;") == "Hi\n\nThere"
    assert html_to_text("<script>x()</script><ul><li>One</li><li>Two</li></ul>") == "• One\n• Two"
    assert html_to_text(None) == ""


@pytest.mark.parametrize(
    "text,country",
    [
        ("Berlin, Germany", "DE"),
        ("San Francisco, CA", "US"),
        ("Remote - US", "US"),
        ("London", "GB"),
        ("Bengaluru, India", "IN"),
        ("Toronto, ON, Canada", "CA"),
        ("Remote", None),
        ("Anywhere", None),
        ("New York, NY", "US"),
        ("Paris, France", "FR"),
    ],
)
def test_guess_country(text, country):
    assert guess_country(text) == country


@pytest.mark.parametrize(
    "text,flags,result",
    [
        ("Remote - US", {}, "remote"),
        ("Hybrid (3 days in office)", {}, "hybrid"),
        ("Berlin", {}, None),
        ("Berlin", {"is_remote": True}, "remote"),
        ("On-site, Austin", {}, "onsite"),
    ],
)
def test_parse_workplace(text, flags, result):
    assert parse_workplace(text, flags) == result


@pytest.mark.parametrize(
    "text,result",
    [
        ("Full-time", "full_time"),
        ("FullTime", "full_time"),
        ("Part Time", "part_time"),
        ("Contract", "contract"),
        ("Contractor", "contract"),
        ("Intern", "internship"),
        ("Temporary", "temporary"),
        ("", None),
        ("Permanent", "full_time"),
    ],
)
def test_parse_employment(text, result):
    assert parse_employment(text) == result


@pytest.mark.parametrize(
    "text,result",
    [
        ("$120,000 - $150,000 a year", (120000, 150000, "USD", "year")),
        ("€60k–80k per year", (60000, 80000, "EUR", "year")),
        ("£45,000", (45000, 45000, "GBP", "year")),
        ("$25 - $30 per hour", (25, 30, "USD", "hour")),
        ("₹12 LPA", (1200000, 1200000, "INR", "year")),
        ("Competitive salary", None),
        ("401k matching", None),
    ],
)
def test_parse_salary(text, result):
    assert parse_salary(text) == result


@pytest.mark.parametrize(
    "text,result",
    [
        ("5+ years of experience with Python", (5, None)),
        ("3-5 years experience", (3, 5)),
        ("at least 2 years of professional experience", (2, None)),
        ("minimum of 7 years", (7, None)),
        ("We value growth", None),
        ("founded 20 years ago", None),
    ],
)
def test_parse_experience(text, result):
    assert parse_experience(text) == result
