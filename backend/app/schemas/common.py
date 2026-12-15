from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator, BeforeValidator

from app.core.countries import COUNTRY_CODES, CURRENCY_CODES
from app.core.text import clean_line


def _blank_to_none(v: object) -> object:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def _http_url(v: str | None) -> str | None:
    if v is None:
        return v
    parts = urlsplit(v)
    if parts.scheme not in ("http", "https") or not parts.hostname or len(v) > 500:
        raise ValueError("Enter a full web address starting with https://")
    return v


def host_in(url: str, domain: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host == domain or host.endswith("." + domain)


def _domain_url(domain: str):
    def check(v: str | None) -> str | None:
        if v is not None and not host_in(v, domain):
            raise ValueError(f"Enter a {domain} address.")
        return v

    return check


def _country(v: str | None) -> str | None:
    if v is None:
        return v
    v = v.upper()
    if v not in COUNTRY_CODES:
        raise ValueError("Unknown country code.")
    return v


def _currency(v: str | None) -> str | None:
    if v is None:
        return v
    v = v.upper()
    if v not in CURRENCY_CODES:
        raise ValueError("Unknown currency code.")
    return v


Blank = BeforeValidator(_blank_to_none)
OptionalUrl = Annotated[str | None, Blank, AfterValidator(_http_url)]
LinkedInUrl = Annotated[
    str | None, Blank, AfterValidator(_http_url), AfterValidator(_domain_url("linkedin.com"))
]
GitHubUrl = Annotated[
    str | None, Blank, AfterValidator(_http_url), AfterValidator(_domain_url("github.com"))
]
Country = Annotated[str | None, Blank, AfterValidator(_country)]
CountryCode = Annotated[str, AfterValidator(_country)]
Currency = Annotated[str | None, Blank, AfterValidator(_currency)]


def _max_len(limit: int) -> AfterValidator:
    """Length limit that ignores None (Field(max_length) raises TypeError on None)."""

    def check(v: str | None) -> str | None:
        if v is not None and len(v) > limit:
            raise ValueError(f"Must be {limit} characters or fewer.")
        return v

    return AfterValidator(check)


def short_text(max_length: int):
    return Annotated[
        str | None,
        Blank,
        AfterValidator(lambda v: clean_line(v) if v else v),
        _max_len(max_length),
    ]


def long_text(max_length: int):
    return Annotated[str | None, Blank, _max_len(max_length)]
