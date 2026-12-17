"""Rule-based resume parsing. Everything here is a suggestion shown for review: nothing is saved
until the candidate approves it. Field names follow the profile schema so the review form can
send them back unchanged."""

import io
import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlsplit

from agents.normalize import guess_country
from app.resume.skills import canonical_slug, curated, skills_for_text

MAX_TEXT = 200_000

# -- text extraction ------------------------------------------------------------------------


def extract_text(data: bytes, kind: str) -> str:
    if kind == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data), strict=False)
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
            if sum(len(p) for p in parts) > MAX_TEXT:
                break
        return "\n".join(parts).strip()[:MAX_TEXT]
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append("   ".join(cell.text for cell in row.cells))
    return "\n".join(parts).strip()[:MAX_TEXT]


# -- vocabulary -------------------------------------------------------------------------------

_HEADINGS = {
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "professional profile",
        "about me",
        "about",
        "objective",
        "career objective",
        "zusammenfassung",
        "profil",
        "über mich",
        "résumé",
        "profil professionnel",
        "resumen",
        "perfil",
        "perfil profesional",
        "sobre mim",
        "resumo",
        "profilo",
        "samenvatting",
        "परिचय",
        "सारांश",
        "ملخص",
        "نبذة",
        "简介",
        "个人简介",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
        "employment",
        "berufserfahrung",
        "erfahrung",
        "berufliche erfahrung",
        "berufspraxis",
        "expérience",
        "expérience professionnelle",
        "expériences professionnelles",
        "experiencia",
        "experiencia laboral",
        "experiencia profesional",
        "experiência",
        "experiência profissional",
        "esperienza",
        "esperienza lavorativa",
        "esperienze professionali",
        "werkervaring",
        "ervaring",
        "अनुभव",
        "कार्य अनुभव",
        "الخبرة",
        "الخبرات",
        "الخبرة العملية",
        "工作经历",
        "工作经验",
    ),
    "education": (
        "education",
        "academic background",
        "education and training",
        "ausbildung",
        "bildung",
        "studium",
        "bildungsweg",
        "formation",
        "éducation",
        "educación",
        "formación",
        "formação",
        "educação",
        "formação acadêmica",
        "istruzione",
        "formazione",
        "opleiding",
        "opleidingen",
        "शिक्षा",
        "التعليم",
        "المؤهلات العلمية",
        "教育背景",
        "教育经历",
    ),
    "skills": (
        "skills",
        "technical skills",
        "key skills",
        "core skills",
        "competencies",
        "core competencies",
        "skills and tools",
        "kenntnisse",
        "fähigkeiten",
        "fachkenntnisse",
        "kompetenzen",
        "compétences",
        "habilidades",
        "competencias",
        "competências",
        "competenze",
        "vaardigheden",
        "कौशल",
        "المهارات",
        "技能",
        "专业技能",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "certification",
        "licenses",
        "licenses and certifications",
        "certifications and licenses",
        "zertifikate",
        "zertifizierungen",
        "certificats",
        "certificaciones",
        "certificações",
        "certificazioni",
        "certificaten",
        "प्रमाणपत्र",
        "الشهادات",
        "证书",
    ),
    "projects": (
        "projects",
        "personal projects",
        "selected projects",
        "projekte",
        "projets",
        "proyectos",
        "projetos",
        "progetti",
        "projecten",
        "परियोजनाएं",
        "المشاريع",
        "项目经历",
        "项目",
    ),
}
_HEADING_OF = {h: section for section, names in _HEADINGS.items() for h in names}

_MONTHS = {
    "jan": 1,
    "january": 1,
    "januar": 1,
    "janv": 1,
    "janvier": 1,
    "ene": 1,
    "enero": 1,
    "janeiro": 1,
    "gen": 1,
    "gennaio": 1,
    "januari": 1,
    "feb": 2,
    "february": 2,
    "februar": 2,
    "févr": 2,
    "fevr": 2,
    "février": 2,
    "febrero": 2,
    "fev": 2,
    "fevereiro": 2,
    "febbraio": 2,
    "februari": 2,
    "mar": 3,
    "march": 3,
    "märz": 3,
    "mär": 3,
    "mars": 3,
    "marzo": 3,
    "março": 3,
    "maart": 3,
    "apr": 4,
    "april": 4,
    "avr": 4,
    "avril": 4,
    "abr": 4,
    "abril": 4,
    "aprile": 4,
    "may": 5,
    "mai": 5,
    "mayo": 5,
    "maio": 5,
    "mag": 5,
    "maggio": 5,
    "mei": 5,
    "jun": 6,
    "june": 6,
    "juni": 6,
    "juin": 6,
    "junio": 6,
    "junho": 6,
    "giu": 6,
    "giugno": 6,
    "jul": 7,
    "july": 7,
    "juli": 7,
    "juil": 7,
    "juillet": 7,
    "julio": 7,
    "julho": 7,
    "lug": 7,
    "luglio": 7,
    "aug": 8,
    "august": 8,
    "août": 8,
    "aout": 8,
    "ago": 8,
    "agosto": 8,
    "augustus": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "septembre": 9,
    "septiembre": 9,
    "set": 9,
    "setembro": 9,
    "settembre": 9,
    "oct": 10,
    "october": 10,
    "okt": 10,
    "oktober": 10,
    "octobre": 10,
    "octubre": 10,
    "out": 10,
    "outubro": 10,
    "ott": 10,
    "ottobre": 10,
    "nov": 11,
    "november": 11,
    "novembre": 11,
    "noviembre": 11,
    "novembro": 11,
    "dec": 12,
    "december": 12,
    "dez": 12,
    "dezember": 12,
    "déc": 12,
    "décembre": 12,
    "dic": 12,
    "diciembre": 12,
    "dezembro": 12,
    "dicembre": 12,
}
_MONTH_RE = "|".join(sorted((re.escape(m) for m in _MONTHS), key=len, reverse=True))
_YYYY = r"(?:19|20)\d{2}"


def _date(p: str) -> str:
    return (
        rf"(?:(?P<{p}mon>{_MONTH_RE})\.?\s+(?P<{p}my>{_YYYY})"
        rf"|(?P<{p}mm>0?[1-9]|1[0-2])[/.](?P<{p}mmy>{_YYYY})"
        rf"|(?P<{p}y>{_YYYY}))"
    )


_PRESENT = (
    r"present|current|currently|now|today|ongoing|heute|bis heute|aktuell|derzeit|"
    r"aujourd'hui|aujourd’hui|actuel|présent|presente|actualidad|actual|atual|o momento|"
    r"oggi|in corso|heden|nu|अब तक|वर्तमान|حتى الآن|الحالي|至今|现在"
)
_RANGE = re.compile(
    _date("s_")
    + r"\s*(?:–|—|-|to|until|bis|à|au|a|até|al|tot|~|～|至)\s*"
    + rf"(?:{_date('e_')}|(?P<present>{_PRESENT}))(?![\w])",
    re.IGNORECASE,
)
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?:\+|00)?\d[\d\s().\-]{5,20}\d")
_URL = re.compile(r"(?:https?://)?(?:www\.)?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?:/[^\s|,;]*)?")
_INSTITUTION = re.compile(
    r"universit|college|school|institut|hochschule|academy|akademie|polytechnic|"
    r"école|escuela|escola|faculdade|facultad|scuola|politecnico|iit\b|جامعة|كلية|大学|学院",
    re.IGNORECASE,
)
_DEGREE = re.compile(
    r"\b(?:bachelor|master|b\.?\s?sc|m\.?\s?sc|b\.?\s?a\b|m\.?\s?a\b|mba|ph\.?\s?d|doctor|"
    r"diploma|diplom|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|licence|licenciatura|"
    r"laurea|associate|abitur|bachiller|bacharelado|mestrado|magister|staatsexamen|"
    r"bachillerato|ingeniero|engenharia)",
    re.IGNORECASE,
)
_TITLE_SPLIT = re.compile(r"\s+(?:—|–|\||@|at|bei|chez|en|em|presso|bij)\s+|,\s+|\s+-\s+")
_TRIM = " \t,;:|—–-()[]•·"


# -- result -----------------------------------------------------------------------------------


@dataclass
class ParsedResume:
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location_text: str | None = None
    country: str | None = None
    city: str | None = None
    current_title: str | None = None
    summary: str | None = None
    years_experience: int | None = None
    experience: list[dict] = field(default_factory=list)
    education: list[dict] = field(default_factory=list)
    certifications: list[dict] = field(default_factory=list)
    projects: list[dict] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    links: dict[str, str | None] = field(
        default_factory=lambda: {"linkedin": None, "github": None, "portfolio": None}
    )
    sources: dict[str, str] = field(default_factory=dict)

    def profile_fields(self) -> dict:
        """The fields a candidate profile accepts, leaving out entries the schema would refuse
        (for example a job without an employer): those are still shown for review."""
        out = {
            "phone": self.phone,
            "country": self.country,
            "city": self.city,
            "current_title": self.current_title,
            "years_experience": self.years_experience,
            "summary": self.summary,
            "linkedin_url": self.links.get("linkedin"),
            "github_url": self.links.get("github"),
            "portfolio_url": self.links.get("portfolio"),
            "experience": [e for e in self.experience if e["title"] and e["company"]][:30],
            "education": [e for e in self.education if e["institution"]][:20],
            "certifications": [c for c in self.certifications if c["name"]][:30],
            "projects": [p for p in self.projects if p["name"]][:20],
            "skills": [s for s in self.skills if len(s) <= 60][:50],
        }
        return {k: v for k, v in out.items() if v not in (None, [], "")}


# -- helpers ----------------------------------------------------------------------------------


def _pieces(text: str) -> list[str]:
    """Lines, with flattened table columns (3+ spaces or tabs) split into separate pieces."""
    out = []
    for raw in text.replace("\r", "\n").split("\n"):
        for piece in re.split(r"\t+| {3,}", raw):
            cleaned = " ".join(piece.replace("\x00", " ").split())
            if cleaned:
                out.append(cleaned)
    return out


def _heading(line: str) -> tuple[str | None, str]:
    """(section, rest of the line) when the line starts a section, else (None, line)."""
    head, sep, rest = line.partition(":")
    key = head.strip(_TRIM + " ").lower()
    if key in _HEADING_OF and (sep or len(line) <= 60):
        return _HEADING_OF[key], rest.strip()
    return None, line


def _ym(groups: dict, prefix: str) -> str | None:
    if groups.get(f"{prefix}mon"):
        return f"{groups[f'{prefix}my']}-{_MONTHS[groups[f'{prefix}mon'].lower()]:02d}"
    if groups.get(f"{prefix}mm"):
        return f"{groups[f'{prefix}mmy']}-{int(groups[f'{prefix}mm']):02d}"
    if groups.get(f"{prefix}y"):
        return f"{groups[f'{prefix}y']}-01"
    return None


def _split_title_company(text: str) -> tuple[str, str]:
    parts = _TITLE_SPLIT.split(text.strip(_TRIM), maxsplit=1)
    if len(parts) == 2 and parts[0] and parts[1]:
        return parts[0].strip(_TRIM)[:160], parts[1].strip(_TRIM)[:160]
    return text.strip(_TRIM)[:160], ""


def _looks_like_name(line: str) -> bool:
    words = line.split()
    return (
        2 <= len(words) <= 4
        and len(line) <= 60
        and not any(ch.isdigit() for ch in line)
        and "@" not in line
        and all(w[0].isupper() for w in words if w[0].isalpha())
        and all(w.replace("-", "").replace("'", "").replace(".", "").isalpha() for w in words)
    )


def _looks_like_title(line: str) -> bool:
    """A job title is a short label, not a sentence: at most 8 words, no digits, no colon, and
    no sentence-ending punctuation."""
    return (
        len(line) <= 80
        and len(line.split()) <= 8
        and not any(ch.isdigit() for ch in line)
        and ":" not in line
        and not line.rstrip().endswith((".", "!", "?"))
    )


MAX_TOKEN = 300
_EDGE = "()<>[]{}\"'“”‘’,;|"


def _words(text: str):
    """Whitespace-separated tokens short enough to be a URL or an address. Matching these one
    at a time keeps the URL and email patterns linear on long unbroken input."""
    for token in text.split():
        token = token.strip(_EDGE)
        if 0 < len(token) <= MAX_TOKEN:
            yield token


def _first_email(text: str) -> str | None:
    for token in _words(text):
        if "@" in token:
            match = _EMAIL.search(token)
            if match:
                return match.group(0)
    return None


def _urls(text: str):
    for token in _words(text):
        if "@" in token:
            continue  # an email address, not a link
        match = _URL.fullmatch(token.rstrip(".:"))
        if match:
            yield match.group(0)


def _contact(line: str) -> bool:
    stripped = line.strip()
    is_url = len(stripped) <= MAX_TOKEN and " " not in stripped and bool(_URL.fullmatch(stripped))
    return bool(_first_email(line) or is_url or _phone_in(line))


def _phone_in(line: str) -> str | None:
    for match in _PHONE.finditer(line):
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if not 7 <= len(digits) <= 15 or _RANGE.search(raw):
            continue
        if raw.startswith("+"):
            return "+" + digits
        if raw.startswith("00"):
            return "+" + digits[2:]
        return raw.strip()
    return None


def _links(text: str) -> dict[str, str | None]:
    found: dict[str, str | None] = {"linkedin": None, "github": None, "portfolio": None}
    for raw in _urls(text):
        url = raw if raw.startswith("http") else f"https://{raw}"
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().removeprefix("www.")
        path = parts.path.rstrip("/")
        if host == "linkedin.com" and path.startswith("/in/") and not found["linkedin"]:
            found["linkedin"] = f"https://linkedin.com{path}"
        elif (
            host == "github.com" and path.count("/") == 1 and len(path) > 1 and not found["github"]
        ):
            found["github"] = f"https://github.com{path}"
        elif (
            raw.startswith("http")
            and "linkedin" not in host
            and "github" not in host
            and not found["portfolio"]
        ):
            found["portfolio"] = url
    return found


def _skill_items(lines: list[str]) -> list[str]:
    items = []
    for line in lines:
        for item in re.split(r"[,;•·|]|\s+-\s+", line):
            item = item.strip(_TRIM)
            if 1 < len(item) <= 50 and not item.isdigit():
                items.append(item)
    return items


def _curated_name(item: str) -> str:
    slug = canonical_slug(item)
    if slug:
        for entry in curated():
            if entry["slug"] == slug:
                return entry["name"]
    return item


# -- sections ---------------------------------------------------------------------------------


def _experience(lines: list[str]) -> list[dict]:
    entries: list[dict] = []
    pending: list[str] = []

    def close(description_lines):
        if entries and description_lines:
            entries[-1]["description"] = " ".join(description_lines)[:2000]

    for line in lines:
        match = _RANGE.search(line)
        if not match:
            pending.append(line)
            continue
        groups = match.groupdict()
        rest = (line[: match.start()] + " " + line[match.end() :]).strip(_TRIM)
        if rest:
            close(pending)
            header = rest
        elif pending:
            close(pending[:-1])
            header = pending[-1]
        else:
            continue
        pending = []
        title, company = _split_title_company(header)
        current = bool(groups.get("present"))
        entries.append(
            {
                "title": title,
                "company": company,
                "location": None,
                "start": _ym(groups, "s_"),
                "end": None if current else _ym(groups, "e_"),
                "current": current,
                "description": None,
            }
        )
    close(pending)
    return entries


def _education(lines: list[str]) -> list[dict]:
    entries: list[dict] = []
    for line in lines:
        years = [int(y) for y in _YEAR.findall(line)]
        text = _YEAR.sub("", line).strip(_TRIM)
        is_school = bool(_INSTITUTION.search(text))
        is_degree = bool(_DEGREE.search(text))
        if is_school and not (is_degree and entries and not entries[-1]["degree"]):
            entries.append(
                {
                    "institution": text[:200],
                    "degree": None,
                    "field": None,
                    "start_year": None,
                    "end_year": None,
                }
            )
        elif is_degree:
            if not entries or entries[-1]["degree"]:
                entries.append(
                    {
                        "institution": "",
                        "degree": None,
                        "field": None,
                        "start_year": None,
                        "end_year": None,
                    }
                )
            entries[-1]["degree"] = text[:160]
        elif not entries:
            continue
        if years and entries:
            if len(years) >= 2:
                entries[-1]["start_year"], entries[-1]["end_year"] = years[0], years[1]
            else:
                entries[-1]["end_year"] = years[0]
    return entries


def _certifications(lines: list[str]) -> list[dict]:
    out = []
    for line in lines:
        years = [int(y) for y in _YEAR.findall(line)]
        name = _YEAR.sub("", line).strip(_TRIM)
        if name:
            out.append({"name": name[:200], "issuer": None, "year": years[-1] if years else None})
    return out


def _projects(lines: list[str]) -> list[dict]:
    out = []
    for line in lines:
        parts = re.split(r"\s+[—–-]\s+|:\s+", line, maxsplit=1)
        name = parts[0].strip(_TRIM)
        if not name:
            continue
        description = parts[1].strip(_TRIM) if len(parts) > 1 else None
        url = next((u for u in _urls(line) if u.startswith("http")), None)
        out.append({"name": name[:200], "description": (description or None), "url": url})
    return out


def _years(experience: list[dict]) -> int | None:
    starts = [e["start"] for e in experience if e["start"]]
    if not starts:
        return None
    today = date.today()
    ends = [
        (today.year, today.month)
        if e["current"] or not e["end"]
        else tuple(map(int, e["end"].split("-")))
        for e in experience
        if e["start"]
    ]
    first = min(tuple(map(int, s.split("-"))) for s in starts)
    last = max(ends)
    months = (last[0] - first[0]) * 12 + (last[1] - first[1])
    return max(0, min(60, months // 12))


# -- entry point ------------------------------------------------------------------------------


def parse_resume(text: str) -> ParsedResume:
    result = ParsedResume()
    pieces = _pieces(text[:MAX_TEXT])
    sections: dict[str, list[str]] = {name: [] for name in _HEADINGS}
    header: list[str] = []
    current: str | None = None
    for piece in pieces:
        section, rest = _heading(piece)
        if section:
            current = section
            if rest:
                sections[section].append(rest)
            continue
        (sections[current] if current else header).append(piece)

    contact_pieces = [p for line in header for p in re.split(r"\s*\|\s*", line)]
    result.email = _first_email(text[:MAX_TEXT])
    result.phone = next((p for p in map(_phone_in, contact_pieces) if p), None)
    result.links = _links("\n".join(header) + "\n" + "\n".join(sum(sections.values(), [])))

    rest = [p for p in contact_pieces if not _contact(p)]
    for piece in rest:
        if result.full_name is None and _looks_like_name(piece):
            result.full_name = piece
            continue
        if result.country is None and "," in piece and guess_country(piece):
            result.location_text = piece[:160]
            result.country = guess_country(piece)
            result.city = piece.split(",")[0].strip()[:120] or None
            continue
        if result.full_name and result.current_title is None and _looks_like_title(piece):
            result.current_title = piece

    result.summary = " ".join(sections["summary"])[:3000] or None
    result.experience = _experience(sections["experience"])
    result.education = _education(sections["education"])
    result.certifications = _certifications(sections["certifications"])
    result.projects = _projects(sections["projects"])
    result.years_experience = _years(result.experience)
    if result.current_title is None and result.experience:
        result.current_title = result.experience[0]["title"] or None

    seen: set[str] = set()
    names = [_curated_name(i) for i in _skill_items(sections["skills"])]
    by_slug = {e["slug"]: e["name"] for e in curated()}
    names += [by_slug[s] for s in skills_for_text("", text[:MAX_TEXT])]
    for name in names:
        if name.lower() not in seen:
            seen.add(name.lower())
            result.skills.append(name)

    for key, value in (
        ("full_name", result.full_name),
        ("email", result.email),
        ("phone", result.phone),
        ("location_text", result.location_text),
        ("current_title", result.current_title),
        ("summary", result.summary),
        ("years_experience", result.years_experience),
        ("experience", result.experience),
        ("education", result.education),
        ("certifications", result.certifications),
        ("projects", result.projects),
        ("skills", result.skills),
        ("links", any(result.links.values()) or None),
    ):
        if value not in (None, [], ""):
            result.sources[key] = "rules"
    return result
