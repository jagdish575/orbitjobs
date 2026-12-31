import json
import re
from pathlib import Path

import pytest

from app.core.email import TEMPLATES, render

LOCALES = Path(__file__).resolve().parents[1] / "app" / "locales"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def load(locale: str) -> dict:
    data = json.loads((LOCALES / f"{locale}.json").read_text(encoding="utf-8"))
    data.pop("_meta", None)
    data.pop("internal", None)
    return data


def flat(data: dict) -> dict[str, str]:
    return {f"{g}.{k}": v for g, items in data.items() for k, v in items.items()}


EN = flat(load("en"))
OTHERS = sorted(p.stem for p in LOCALES.glob("*.json") if p.stem != "en")


def test_thirty_locales():
    assert len(OTHERS) + 1 == 30


@pytest.mark.parametrize("locale", OTHERS)
def test_same_keys_and_placeholders(locale):
    strings = flat(load(locale))
    assert set(strings) == set(EN)
    for key, value in strings.items():
        assert set(PLACEHOLDER.findall(value)) == set(PLACEHOLDER.findall(EN[key])), (locale, key)


@pytest.mark.parametrize("locale", OTHERS)
def test_actually_translated(locale):
    strings = flat(load(locale))
    same = sum(1 for k, v in strings.items() if v == EN[k])
    assert same / len(strings) < 0.15, locale


@pytest.mark.parametrize("locale", ["en", *OTHERS])
def test_every_template_renders(locale):
    context = {
        "name": "Ana",
        "link": "https://x.test/a?token=t",
        "login_link": "https://x.test/login",
        "reset_link": "https://x.test/reset",
        "alert": "Python",
        "count": "2",
        "percent": "40",
        "company": "Acme",
        "inviter": "Ravi",
        "note": "Missing website",
        "jobs": [
            {
                "title": "Dev <b>",
                "company": "Acme",
                "location": "Berlin",
                "url": "https://x.test/j",
                "match": 80,
            }
        ],
        "unsubscribe_url": "https://x.test/u",
        "preferences_url": "https://x.test/p",
    }
    for template in TEMPLATES:
        mail = render(template, locale, context)
        assert mail.subject and mail.text and mail.html
        assert "{" not in mail.subject and "{" not in mail.text
        assert "Dev <b>" not in mail.html  # values are escaped


def test_recruiter_invite_template_exists():
    assert "recruiter_invite" in TEMPLATES
    mail = render(
        "recruiter_invite", "de", {"inviter": "Ravi", "company": "Acme", "link": "https://x.test/a"}
    )
    assert "Acme" in mail.subject and "Ravi" in mail.text


def test_rtl_locales():
    assert 'dir="rtl"' in render("welcome", "ar", {"name": "x", "link": "https://x.test"}).html
    assert 'dir="rtl"' in render("welcome", "ur", {"name": "x", "link": "https://x.test"}).html
    assert 'dir="ltr"' in render("welcome", "de", {"name": "x", "link": "https://x.test"}).html


def test_unknown_locale_falls_back_to_english():
    assert (
        render("welcome", "xx", {"name": "x", "link": "https://x.test"}).subject
        == "Welcome to JobOrbit AI"
    )


def test_existing_english_wording_kept():
    mail = render(
        "account_exists", "en", {"name": "x", "login_link": "https://a", "reset_link": "https://b"}
    )
    assert mail.subject == "You already have a JobOrbit AI account"
    verify = render(
        "verify_email", "de", {"name": "x", "link": "https://x.test/de/verify-email?token=abc"}
    )
    assert "https://x.test/de/verify-email?token=abc" in verify.text
