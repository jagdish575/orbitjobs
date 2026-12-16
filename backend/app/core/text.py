import ipaddress
import re
import unicodedata
import uuid


def slugify(value: str, max_length: int = 80) -> str:
    """ASCII URL slug. Falls back to a short random id for scripts with no ASCII form."""
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:max_length].strip("-")
    return slug or uuid.uuid4().hex[:10]


def skill_key(value: str) -> str:
    """Identity for a skill: case/space-insensitive but keeps + # . so C++ != C."""
    return re.sub(r"\s+", "-", value.strip().lower())[:90]


def clean_line(value: str) -> str:
    return " ".join(value.split())


def host_encodes(host: str) -> bool:
    """False for names DNS cannot carry: empty labels, labels over 63 characters, bad IDNA."""
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    try:
        host.encode("idna")
    except UnicodeError:
        return False
    return True


_SYNONYMS = {
    "sr": "senior",
    "jr": "junior",
    "mgr": "manager",
    "eng": "engineer",
    "&": "and",
    "parttime": "part-time",
    "fulltime": "full-time",
    "ft": "full-time",
    "pt": "part-time",
}
# Words that describe where/how, not which role; syndicated copies add or drop them freely.
_NOISE = {
    "remote",
    "hybrid",
    "onsite",
    "on-site",
    "the",
    "a",
    "an",
    "-",
    "–",
    "—",
    "/",
    "|",
    "and",
    "of",
}


def title_tokens(text: str | None) -> frozenset[str]:
    """Normalised words of a job title or place: synonyms folded, filler words dropped."""
    words = re.findall(r"[\w+#.&-]+", (text or "").lower())
    out = set()
    for word in words:
        word = word.strip(".-")
        word = _SYNONYMS.get(word, word)
        if word and word not in _NOISE:
            out.add(word)
    return frozenset(out)
