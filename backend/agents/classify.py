"""Rule-based classification. Deterministic first; AI only fills what this leaves empty."""

import re

# Order matters only for ties: more specific categories first.
_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "ai-machine-learning": [
        "machine learning",
        "ml ",
        "ml engineer",
        "ai engineer",
        "artificial intelligence",
        "deep learning",
        "llm",
        "nlp",
        "computer vision",
        "research scientist",
    ],
    "data-science": [
        "data scien",
        "data engineer",
        "data analyst",
        "analytics",
        "business intelligence",
        "bi developer",
        "data platform",
        "statistician",
    ],
    "cybersecurity": ["security", "infosec", "penetration", "soc analyst", "appsec", "threat"],
    "it-infrastructure": [
        "site reliability",
        "sre",
        "devops",
        "infrastructure",
        "platform engineer",
        "network engineer",
        "systems administrator",
        "sysadmin",
        "it support",
        "cloud engineer",
    ],
    "software-development": [
        "software",
        "engineer",
        "developer",
        "backend",
        "back-end",
        "frontend",
        "front-end",
        "full stack",
        "fullstack",
        "mobile",
        "ios",
        "android",
        "programmer",
        "qa automation",
        "sdet",
    ],
    "product-management": [
        "product manager",
        "product owner",
        "product lead",
        "program manager",
        "technical program",
    ],
    "design": [
        "designer",
        "ux",
        "ui ",
        "user experience",
        "user research",
        "creative director",
        "illustrator",
    ],
    "accounting": [
        "accountant",
        "accounting",
        "accounts payable",
        "accounts receivable",
        "bookkeep",
        "payroll",
        "controller",
        "tax ",
    ],
    "banking": ["bank", "teller", "loan officer", "credit officer", "wealth management"],
    "finance": [
        "finance",
        "financial",
        "fp&a",
        "treasury",
        "investment",
        "credit risk",
        "risk analyst",
        "actuar",
        "underwrit",
    ],
    "marketing": [
        "marketing",
        "seo",
        "content",
        "brand",
        "growth",
        "communications",
        "social media",
        "pr ",
    ],
    "sales": [
        "sales",
        "account executive",
        "business development",
        "account manager",
        "sdr",
        "bdr",
        "partnerships",
    ],
    "customer-support": [
        "customer support",
        "customer service",
        "support specialist",
        "customer success",
        "help desk",
        "technical support",
        "support engineer",
    ],
    "healthcare": [
        "nurse",
        "physician",
        "doctor",
        "clinical",
        "medical",
        "pharmac",
        "therapist",
        "dental",
        "healthcare",
        "patient",
        "caregiver",
    ],
    "education": [
        "teacher",
        "tutor",
        "instructor",
        "lecturer",
        "professor",
        "curriculum",
        "education",
    ],
    "engineering": [
        "mechanical engineer",
        "electrical engineer",
        "civil engineer",
        "hardware engineer",
        "embedded",
        "firmware",
        "chemical engineer",
        "structural",
    ],
    "manufacturing": [
        "manufacturing",
        "production",
        "machinist",
        "assembly",
        "plant ",
        "quality inspector",
    ],
    "hospitality": ["hotel", "chef", "cook", "restaurant", "barista", "hospitality", "housekeep"],
    "retail": ["retail", "store", "cashier", "merchandis"],
    "logistics": [
        "logistics",
        "supply chain",
        "warehouse",
        "procurement",
        "fleet",
        "shipping",
        "driver",
    ],
    "human-resources": [
        "recruit",
        "talent acquisition",
        "human resources",
        "hr ",
        "people partner",
        "people operations",
        "hrbp",
    ],
    "legal": ["legal", "counsel", "attorney", "lawyer", "paralegal", "compliance"],
    "operations": [
        "operations",
        "office manager",
        "administrative",
        "executive assistant",
        "chief of staff",
    ],
    "government": ["government", "public sector", "civil service", "municipal"],
}

_SENIORITY = [
    ("executive", r"\b(vp|vice president|chief|head of|director|cto|ceo|cfo|coo)\b"),
    ("principal", r"\b(principal|distinguished)\b"),
    ("lead", r"\b(staff|lead|manager|tech lead)\b"),
    ("intern", r"\b(intern|internship|trainee|apprentice)\b"),
    ("junior", r"\b(junior|jr\.?|graduate|entry[- ]level|associate)\b"),
    ("senior", r"\b(senior|sr\.?)\b"),
    ("mid", r"\b(mid[- ]level|intermediate)\b"),
]


def _score(text: str, keywords: list[str]) -> int:
    padded = f" {text} "
    return sum(1 for k in keywords if k in padded)


def classify_category(title: str, department: str | None, text: str | None) -> str | None:
    title_l = title.lower()
    dept_l = (department or "").lower()
    body_l = (text or "").lower()[:3000]
    best, best_score = None, 0
    for slug, keywords in _CATEGORY_KEYWORDS.items():
        score = (
            _score(title_l, keywords) * 3
            + _score(dept_l, keywords) * 2
            + min(_score(body_l, keywords), 2)
        )
        if score > best_score:
            best, best_score = slug, score
    return best if best_score >= 2 else None


def classify_seniority(title: str, years_min: int | None) -> str | None:
    title_l = title.lower()
    for level, pattern in _SENIORITY:
        if re.search(pattern, title_l):
            return level
    if years_min is None:
        return None
    if years_min >= 8:
        return "lead"
    if years_min >= 5:
        return "senior"
    if years_min >= 2:
        return "mid"
    return "junior"
