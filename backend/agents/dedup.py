"""Four-layer duplicate detection. Every layer requires the same company, so two employers'
similar roles are never merged; fuzzy layers also require the same location."""

import math
import re
from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.normalize import canonical_url, content_hash
from app.models import Company, Job, JobStatus

DESC_DUPLICATE = 90
DESC_REVIEW = 70
SEMANTIC_MIN = 0.95


@dataclass
class CandidateJob:
    title: str
    location_text: str | None
    country: str | None
    description_text: str
    apply_url: str | None
    source_url: str | None


@dataclass
class DupMatch:
    job_id: object
    layer: str
    score: float
    needs_review: bool = False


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


def _tokens(text: str | None) -> frozenset[str]:
    words = re.findall(r"[\w+#.&-]+", (text or "").lower())
    out = set()
    for word in words:
        word = word.strip(".-")
        word = _SYNONYMS.get(word, word)
        if word and word not in _NOISE:
            out.add(word)
    return frozenset(out)


def _same_title(a: str, b: str) -> bool:
    """Same role only if the titles have the same words. Any extra word ("Senior", "2nd Shift",
    "German speaking", "CCM") marks a different position, even at the same company."""
    return _tokens(a) == _tokens(b)


def _same_location(job: Job, cand: CandidateJob) -> bool:
    if job.location_text and cand.location_text:
        return _tokens(job.location_text) == _tokens(cand.location_text)
    return bool(job.country) and job.country == cand.country


def _cosine(u: list[float], v: list[float]) -> float:
    dot = sum(x * y for x, y in zip(u, v, strict=False))
    norm = math.sqrt(sum(x * x for x in u)) * math.sqrt(sum(y * y for y in v))
    return dot / norm if norm else 0.0


def find_duplicate(
    db: Session, cand: CandidateJob, company: Company, provider=None, exclude_job_id=None
) -> DupMatch | None:
    live = Job.status != JobStatus.rejected
    if exclude_job_id is not None:
        live = live & (Job.id != exclude_job_id)
    same_company = Job.company_id == company.id

    urls = {canonical_url(u) for u in (cand.apply_url, cand.source_url) if u}
    if urls:
        hit = db.scalar(select(Job.id).where(live, same_company, Job.canonical_url.in_(urls)))
        if hit:
            return DupMatch(hit, "url", 1.0)

    digest = content_hash(company.name, cand.title, cand.location_text, cand.description_text)
    hit = db.scalar(select(Job.id).where(live, same_company, Job.content_hash == digest))
    if hit:
        return DupMatch(hit, "hash", 1.0)

    rows = (
        db.scalars(
            select(Job)
            .where(live, same_company)
            .order_by(Job.first_discovered_at.desc())
            .limit(500)
        )
        .unique()
        .all()
    )
    desc_l = cand.description_text.lower()[:5000]
    similar: list[Job] = []
    review: DupMatch | None = None
    for job in rows:
        if not _same_title(cand.title, job.title) or not _same_location(job, cand):
            continue
        similar.append(job)
        desc_score = fuzz.token_sort_ratio(desc_l, (job.description or "").lower()[:5000])
        if desc_score >= DESC_DUPLICATE:
            return DupMatch(job.id, "fuzzy", desc_score / 100)
        if desc_score >= DESC_REVIEW and review is None:
            review = DupMatch(job.id, "fuzzy", desc_score / 100, needs_review=True)

    if similar and provider is not None and hasattr(provider, "embed"):
        texts = [cand.description_text[:4000]] + [(j.description or "")[:4000] for j in similar[:5]]
        try:
            vectors = provider.embed(texts)
        except Exception:  # noqa: BLE001 - the semantic layer is optional; never lose the record
            vectors = None
        if vectors and len(vectors) == len(texts):
            for job, vector in zip(similar[:5], vectors[1:], strict=False):
                score = _cosine(vectors[0], vector)
                if score >= SEMANTIC_MIN:
                    return DupMatch(job.id, "semantic", score)
    return review


__all__ = ["CandidateJob", "DupMatch", "find_duplicate"]
