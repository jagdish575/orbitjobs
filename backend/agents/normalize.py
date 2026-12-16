"""Deterministic normalisation used before any AI step."""

import hashlib
import html
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup

_TRACKING = re.compile(
    r"^(utm_.*|gclid|fbclid|msclkid|gh_src|gh_jid_src|lever-source|lever-origin|"
    r"source|src|ref|referrer|mc_.*|_hs.*|trk|trackingid)$",
    re.I,
)


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    netloc = host if parts.port in (None, 80, 443) else f"{host}:{parts.port}"
    query = urlencode(
        sorted(
            (k, v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not _TRACKING.match(k)
        )
    )
    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), netloc, path, query, ""))


def _norm(text: str | None) -> str:
    return " ".join(html_to_text(text or "").lower().split())


def content_hash(company: str, title: str, location: str | None, description: str | None) -> str:
    joined = "\x1f".join(_norm(x) for x in (company, title, location, description))
    return hashlib.sha256(joined.encode()).hexdigest()


_BLOCKS = {
    "p",
    "div",
    "section",
    "article",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "br",
    "tr",
    "ul",
    "ol",
}


def html_to_text(value: str | None) -> str:
    if not value:
        return ""
    text = value
    for _ in range(2):  # Greenhouse double-encodes; unescape until stable
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    if "<" not in text:
        return re.sub(r"[ \t]+", " ", text).strip()
    soup = BeautifulSoup(text, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    for li in soup.find_all("li"):
        li.insert_before("\n• ")
        li.unwrap()
    for tag in soup.find_all(_BLOCKS):
        tag.insert_before("\n\n")
        tag.insert_after("\n\n")
    raw = soup.get_text()
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in raw.splitlines()]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    result = "\n".join(out).strip()
    result = re.sub(r"\n{3,}", "\n\n", result)
    return re.sub(r"\n\n(• )", r"\n\1", result)


_COUNTRIES = {
    "united states": "US",
    "usa": "US",
    "us": "US",
    "u.s.": "US",
    "america": "US",
    "united kingdom": "GB",
    "uk": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "germany": "DE",
    "deutschland": "DE",
    "france": "FR",
    "spain": "ES",
    "italy": "IT",
    "netherlands": "NL",
    "belgium": "BE",
    "ireland": "IE",
    "portugal": "PT",
    "poland": "PL",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "finland": "FI",
    "switzerland": "CH",
    "austria": "AT",
    "czechia": "CZ",
    "czech republic": "CZ",
    "romania": "RO",
    "greece": "GR",
    "ukraine": "UA",
    "turkey": "TR",
    "türkiye": "TR",
    "israel": "IL",
    "united arab emirates": "AE",
    "uae": "AE",
    "saudi arabia": "SA",
    "egypt": "EG",
    "nigeria": "NG",
    "kenya": "KE",
    "south africa": "ZA",
    "india": "IN",
    "pakistan": "PK",
    "bangladesh": "BD",
    "sri lanka": "LK",
    "china": "CN",
    "hong kong": "HK",
    "taiwan": "TW",
    "japan": "JP",
    "south korea": "KR",
    "korea": "KR",
    "singapore": "SG",
    "malaysia": "MY",
    "indonesia": "ID",
    "philippines": "PH",
    "vietnam": "VN",
    "thailand": "TH",
    "australia": "AU",
    "new zealand": "NZ",
    "canada": "CA",
    "mexico": "MX",
    "brazil": "BR",
    "argentina": "AR",
    "chile": "CL",
    "colombia": "CO",
    "peru": "PE",
    "estonia": "EE",
    "latvia": "LV",
    "lithuania": "LT",
    "hungary": "HU",
    "bulgaria": "BG",
    "serbia": "RS",
    "croatia": "HR",
    "slovakia": "SK",
    "slovenia": "SI",
    "luxembourg": "LU",
    "iceland": "IS",
    "costa rica": "CR",
    "uruguay": "UY",
}
_CITIES = {
    "san francisco": "US",
    "new york": "US",
    "nyc": "US",
    "seattle": "US",
    "austin": "US",
    "boston": "US",
    "chicago": "US",
    "los angeles": "US",
    "denver": "US",
    "atlanta": "US",
    "washington": "US",
    "miami": "US",
    "san diego": "US",
    "palo alto": "US",
    "mountain view": "US",
    "london": "GB",
    "manchester": "GB",
    "edinburgh": "GB",
    "berlin": "DE",
    "munich": "DE",
    "hamburg": "DE",
    "frankfurt": "DE",
    "paris": "FR",
    "madrid": "ES",
    "barcelona": "ES",
    "amsterdam": "NL",
    "dublin": "IE",
    "lisbon": "PT",
    "warsaw": "PL",
    "stockholm": "SE",
    "copenhagen": "DK",
    "oslo": "NO",
    "helsinki": "FI",
    "zurich": "CH",
    "vienna": "AT",
    "prague": "CZ",
    "tel aviv": "IL",
    "dubai": "AE",
    "bengaluru": "IN",
    "bangalore": "IN",
    "mumbai": "IN",
    "delhi": "IN",
    "new delhi": "IN",
    "hyderabad": "IN",
    "pune": "IN",
    "chennai": "IN",
    "gurgaon": "IN",
    "gurugram": "IN",
    "noida": "IN",
    "tokyo": "JP",
    "seoul": "KR",
    "sydney": "AU",
    "melbourne": "AU",
    "toronto": "CA",
    "vancouver": "CA",
    "montreal": "CA",
    "são paulo": "BR",
    "sao paulo": "BR",
    "mexico city": "MX",
    "buenos aires": "AR",
    "lagos": "NG",
    "nairobi": "KE",
    "cape town": "ZA",
    "shanghai": "CN",
    "beijing": "CN",
    "jakarta": "ID",
    "manila": "PH",
}
_US_STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE "
    "NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
_CA_PROVINCES = set("ON QC BC AB MB SK NS NB NL PE".split())


def guess_country(location: str | None) -> str | None:
    if not location:
        return None
    text = location.strip()
    parts = [p.strip() for p in re.split(r"[,\-–/|()]", text) if p.strip()]
    for part in reversed(parts):
        key = part.lower().rstrip(".")
        if key in _COUNTRIES:
            return _COUNTRIES[key]
    for part in parts:
        if part.lower() in _CITIES:
            return _CITIES[part.lower()]
    for part in parts[1:]:
        if part in _CA_PROVINCES and "canada" not in text.lower() and len(parts) >= 2:
            return "CA"
        if part in _US_STATES:
            return "US"
    return None


def parse_workplace(text: str | None, flags: dict[str, bool] | None = None) -> str | None:
    value = (text or "").lower()
    if "hybrid" in value:
        return "hybrid"
    if (flags or {}).get("is_remote") or re.search(
        r"\bremote\b|work from home|wfh|anywhere", value
    ):
        return "remote"
    if re.search(r"on[\s-]?site|in[\s-]office|onsite", value):
        return "onsite"
    return None


def parse_employment(text: str | None) -> str | None:
    value = re.sub(r"[\s_-]+", "", (text or "").lower())
    if not value:
        return None
    if "intern" in value:
        return "internship"
    if "parttime" in value:
        return "part_time"
    if "contract" in value or "freelance" in value:
        return "contract"
    if "temp" in value:
        return "temporary"
    if "fulltime" in value or "permanent" in value or value == "regular":
        return "full_time"
    return None


_CUR = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "usd": "USD",
    "eur": "EUR",
    "gbp": "GBP",
    "inr": "INR",
    "cad": "CAD",
    "aud": "AUD",
    "chf": "CHF",
    "sgd": "SGD",
}
_CURRENCY = r"[$€£₹]|\b(?:usd|eur|gbp|inr|cad|aud|chf|sgd)\b"
_NUMBER = r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?"
_SALARY = re.compile(
    rf"(?P<cur>{_CURRENCY})\s*(?P<a>{_NUMBER})\s*(?P<as>k|lpa|lakh)?"
    rf"(?:\s*(?:-|–|—|to)\s*(?:{_CURRENCY})?\s*(?P<b>{_NUMBER})\s*(?P<bs>k|lpa|lakh)?)?",
    re.I,
)
_MULTIPLIER = {"k": 1_000, "lpa": 100_000, "lakh": 100_000}


def _amount(number: str, suffix: str | None) -> int:
    return int(round(float(number.replace(",", "")) * _MULTIPLIER.get((suffix or "").lower(), 1)))


def parse_salary(text: str | None) -> tuple[int, int, str, str] | None:
    """First currency-marked amount or range. Bare numbers (\"401k\") never match."""
    match = _SALARY.search(text or "")
    if not match:
        return None
    # "60k–80k" and "60–80k": a suffix on either side applies to both.
    suffix = match.group("as") or match.group("bs")
    low = _amount(match.group("a"), suffix)
    high = _amount(match.group("b"), match.group("bs") or suffix) if match.group("b") else low
    tail = (text or "")[match.end() : match.end() + 25].lower()
    if re.search(r"hour|/\s*hr|\bhr\b", tail):
        period = "hour"
    elif re.search(r"month|/\s*mo\b", tail):
        period = "month"
    else:
        period = "year"
        if high < 1000:
            return None  # "$50" with no period is not an annual salary
    return low, max(low, high), _CUR[match.group("cur").lower()], period


def parse_experience(text: str | None) -> tuple[int, int | None] | None:
    if not text:
        return None
    t = text.lower()
    patterns = [
        (r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\+?\s*(?:years?|yrs?)", "range"),
        (r"(\d{1,2})\s*\+\s*(?:years?|yrs?)", "min"),
        (r"(?:at least|minimum(?: of)?|min\.?)\s*(\d{1,2})\s*(?:years?|yrs?)", "min"),
        (r"(\d{1,2})\s*(?:years?|yrs?)\s+(?:of\s+)?(?:[a-z/-]+\s+){0,3}experience", "min"),
    ]
    for regex, kind in patterns:
        match = re.search(regex, t)
        if match:
            if kind == "range":
                low, high = int(match.group(1)), int(match.group(2))
                if low <= high <= 40:
                    return low, high
                continue
            value = int(match.group(1))
            if value <= 40:
                return value, None
    return None
