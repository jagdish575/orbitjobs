"""Resume upload, extraction and the review-then-apply step. The profile changes only in
apply_extraction(), and only for the fields the candidate sent back. Resume text is never
logged: errors carry codes, never content."""

import dataclasses
import logging
import re
from datetime import UTC, datetime

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_engine.services import ai_resume_facts
from app.models import Resume, ResumeExtraction, User
from app.resume.files import MAX_BYTES, MIME, ResumeFileError, check_file
from app.resume.parse import extract_text, parse_resume
from app.resume.storage import delete_resume_file, store_resume
from app.schemas.profile import CandidateProfileIn
from app.schemas.resume import APPLYABLE, LIST_FIELDS, ApplyIn, ExtractionOut, ResumeOut
from app.services.profile import get_or_create_profile, profile_out, update_profile

log = logging.getLogger(__name__)

MAX_RESUMES = 5
AI_FIELDS = (
    "full_name",
    "phone",
    "current_title",
    "summary",
    "years_experience",
    "experience",
    "education",
    "certifications",
    "projects",
    "skills",
)
MESSAGES = {
    "too_large": "The file is larger than 5 MB.",
    "unsupported_type": "Upload a PDF or a Word (.docx) file.",
    "encrypted": "The PDF is password-protected. Upload a version without a password.",
    "active_content": "The PDF contains scripts or attached files. Save it again as a plain PDF.",
    "macros": "The document contains macros. Save it as a regular .docx file.",
    "archive_too_large": "The document is too large to process.",
    "too_many_pages": "The PDF has more than 50 pages.",
    "infected": "The file failed the virus scan and was deleted.",
    "scan_unavailable": (
        "Uploads are paused because the virus scanner is unavailable. Try again later."
    ),
    "unreadable": "We could not read text from this file. Try another format.",
    "resume_limit": "You can keep up to 5 resumes. Delete one to upload another.",
}


def file_error(code: str) -> HTTPException:
    status = {"scan_unavailable": 503, "resume_limit": 409}.get(code, 422)
    return HTTPException(status, detail={"code": code, "message": MESSAGES[code]})


def safe_name(name: str | None) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(ch for ch in base if ch.isprintable()).strip()
    return base[:200] or "resume"


def _fields(parsed) -> dict:
    data = dataclasses.asdict(parsed)
    links = data.pop("links")
    data.pop("sources")
    data["linkedin_url"] = links.get("linkedin")
    data["github_url"] = links.get("github")
    data["portfolio_url"] = links.get("portfolio")
    return data


def upload_resume(
    db: Session, user: User, data: bytes, filename: str | None, use_ai: bool, scanner, provider
) -> tuple[Resume, ResumeExtraction]:
    count = db.scalar(select(func.count()).select_from(Resume).where(Resume.user_id == user.id))
    if count >= MAX_RESUMES:
        raise file_error("resume_limit")
    try:
        if len(data) > MAX_BYTES:
            raise ResumeFileError("too_large")
        if scanner is not None:
            scanner.scan(data)  # before any library opens the file
        kind = check_file(data)
        text = extract_text(data, kind)
    except ResumeFileError as err:
        raise file_error(err.code) from None
    except Exception:  # a parser bug in a library: never echo the content
        log.warning("resume text extraction failed", extra={"context": {"kind": "resume"}})
        raise file_error("unreadable") from None

    parsed = parse_resume(text)
    fields = _fields(parsed)
    sources = dict(parsed.sources)
    for key in ("linkedin_url", "github_url", "portfolio_url"):
        if fields[key]:
            sources[key] = "rules"
    ai_used = ai_unavailable = False
    if use_ai:
        missing = {k for k in AI_FIELDS if fields.get(k) in (None, [], "")}
        suggested, ai_unavailable = ai_resume_facts(provider, text, missing)
        for key, value in suggested.items():
            fields[key] = value
            sources[key] = "ai"
        ai_used = bool(suggested)

    key = store_resume(data, kind)
    resume = Resume(
        user_id=user.id,
        file_key=key,
        original_name=safe_name(filename),
        mime=MIME[kind],
        size_bytes=len(data),
        scan_status="clean" if scanner is not None else "skipped",
        is_primary=count == 0,
    )
    db.add(resume)
    db.flush()
    extraction = ResumeExtraction(
        resume_id=resume.id,
        fields=fields,
        sources=sources,
        raw_text=text,
        ai_used=ai_used,
        ai_unavailable=ai_unavailable,
    )
    db.add(extraction)
    db.flush()
    return resume, extraction


def get_own(db: Session, user: User, resume_id) -> Resume:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(404)
    return resume


def extraction_of(db: Session, resume: Resume) -> ResumeExtraction:
    extraction = db.scalar(select(ResumeExtraction).where(ResumeExtraction.resume_id == resume.id))
    if extraction is None:
        raise HTTPException(404)
    return extraction


def extraction_out(db: Session, user: User, resume: Resume, ex: ResumeExtraction) -> ExtractionOut:
    profile = get_or_create_profile(db, user)
    return ExtractionOut(
        resume_id=resume.id,
        status=ex.status,
        fields=ex.fields,
        sources=ex.sources,
        ai_used=ex.ai_used,
        ai_unavailable=ex.ai_unavailable,
        scan_status=resume.scan_status,
        current=profile_out(profile, user).model_dump(mode="json"),
    )


def _wipe(ex: ResumeExtraction, status: str) -> None:
    """After review nothing read from the file is kept: neither the text nor the details."""
    ex.status = status
    ex.raw_text = None
    ex.fields, ex.sources = {}, {}
    ex.wiped_at = datetime.now(UTC)


def apply_extraction(db: Session, user: User, resume: Resume, body: ApplyIn):
    unknown = set(body.fields) - set(APPLYABLE)
    if unknown:
        raise RequestValidationError(
            [
                {
                    "type": "extra_forbidden",
                    "loc": ("body", "fields", k),
                    "msg": "Not a profile field",
                    "input": None,
                }
                for k in sorted(unknown)
            ]
        )
    profile = get_or_create_profile(db, user)
    current = profile_out(profile, user).model_dump()
    updates = {k: v for k, v in body.fields.items() if k != "full_name"}
    for name in LIST_FIELDS:
        if name in updates and body.lists.get(name, "add") == "add":
            existing = current.get(name) or []
            if name == "skills":
                seen = {s.lower() for s in existing}
                updates[name] = existing + [s for s in updates[name] if str(s).lower() not in seen]
            else:
                updates[name] = existing + list(updates[name])
    try:
        data = CandidateProfileIn.model_validate(updates)
        full_name = body.fields.get("full_name")
        if full_name is not None:
            full_name = " ".join(str(full_name).split())
            if not 1 <= len(full_name) <= 120:
                raise RequestValidationError(
                    [
                        {
                            "type": "string_too_long",
                            "loc": ("body", "fields", "full_name"),
                            "msg": "Enter 1 to 120 characters",
                            "input": None,
                        }
                    ]
                )
    except ValidationError as err:
        raise RequestValidationError(err.errors()) from None
    update_profile(db, profile, data)
    if full_name:
        user.full_name = full_name
    _wipe(extraction_of(db, resume), "applied")
    db.flush()
    return profile_out(profile, user)


def discard_extraction(db: Session, resume: Resume) -> None:
    _wipe(extraction_of(db, resume), "discarded")


def make_primary(db: Session, user: User, resume: Resume) -> None:
    for other in db.scalars(select(Resume).where(Resume.user_id == user.id)):
        other.is_primary = other.id == resume.id
    db.flush()


def delete_resume(db: Session, user: User, resume: Resume) -> None:
    was_primary = resume.is_primary
    key = resume.file_key
    db.delete(resume)
    db.flush()
    if was_primary:
        newest = db.scalar(
            select(Resume)
            .where(Resume.user_id == user.id)
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
        if newest:
            newest.is_primary = True
    db.flush()
    delete_resume_file(key)


def list_resumes(db: Session, user: User) -> list[ResumeOut]:
    rows = db.execute(
        select(Resume, ResumeExtraction.status)
        .outerjoin(ResumeExtraction, ResumeExtraction.resume_id == Resume.id)
        .where(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
    ).all()
    return [
        ResumeOut.model_validate(r).model_copy(update={"review_pending": status == "pending"})
        for r, status in rows
    ]


def wipe_old_text(db: Session, older_than_days: int = 7) -> int:
    from datetime import timedelta

    cutoff = datetime.now(UTC) - timedelta(days=older_than_days)
    rows = db.scalars(
        select(ResumeExtraction).where(
            ResumeExtraction.wiped_at.is_(None), ResumeExtraction.created_at < cutoff
        )
    ).all()
    for ex in rows:
        ex.raw_text = None
        ex.fields, ex.sources = {}, {}
        ex.wiped_at = datetime.now(UTC)
    db.flush()
    return len(rows)
