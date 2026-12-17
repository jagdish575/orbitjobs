import uuid
from urllib.parse import quote

import redis
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.candidate import candidate
from app.core.config import get_settings
from app.core.db import get_db
from app.core.ratelimit import RateLimiter
from app.core.redis import get_redis
from app.models import AgentConfiguration, User
from app.resume.clamav import get_scanner
from app.resume.files import MAX_BYTES, ResumeFileError
from app.resume.storage import resume_path
from app.schemas.profile import CandidateProfileOut
from app.schemas.resume import ApplyIn, ExtractionOut, ResumeOut, ResumePatch, UploadOut
from app.services import resumes as svc

router = APIRouter(prefix="/candidate/resumes", tags=["resumes"])


def get_resume_scanner():
    """The configured scanner, None when scanning is switched off (development and test only),
    or 503 when it is required but not configured."""
    try:
        return get_scanner(get_settings())
    except ResumeFileError as err:
        raise svc.file_error(err.code) from None


def get_resume_ai(db: Session = Depends(get_db), r: redis.Redis = Depends(get_redis)):
    from ai_engine import get_resume_provider

    config = db.get(AgentConfiguration, 1)
    budget = config.ai_resume_daily_tokens if config else 2000
    return get_resume_provider(r, budget=lambda: budget)


@router.post("", status_code=201, response_model=UploadOut)
def upload(
    file: UploadFile = File(...),
    use_ai: bool = Form(False),
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
    scanner=Depends(get_resume_scanner),
    provider=Depends(get_resume_ai),
):
    if not RateLimiter(r, f"resume-upload:{user.id}", 10, 3600).hit():
        raise HTTPException(
            429, detail={"code": "rate_limited", "message": "Too many uploads. Try again later."}
        )
    data = file.file.read(MAX_BYTES + 1)
    resume, extraction = svc.upload_resume(db, user, data, file.filename, use_ai, scanner, provider)
    db.commit()
    return UploadOut(
        resume=ResumeOut.model_validate(resume).model_copy(update={"review_pending": True}),
        extraction=svc.extraction_out(db, user, resume, extraction),
    )


@router.get("", response_model=list[ResumeOut])
def list_resumes(user: User = Depends(candidate), db: Session = Depends(get_db)):
    return svc.list_resumes(db, user)


@router.patch("/{resume_id}", response_model=ResumeOut)
def patch_resume(
    resume_id: uuid.UUID,
    body: ResumePatch,
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
):
    resume = svc.get_own(db, user, resume_id)
    svc.make_primary(db, user, resume)
    db.commit()
    return ResumeOut.model_validate(resume)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(
    resume_id: uuid.UUID, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    svc.delete_resume(db, user, svc.get_own(db, user, resume_id))
    db.commit()
    return Response(status_code=204)


@router.get("/{resume_id}/file")
def download(resume_id: uuid.UUID, user: User = Depends(candidate), db: Session = Depends(get_db)):
    resume = svc.get_own(db, user, resume_id)
    path = resume_path(resume.file_key)
    if path is None or not path.exists():
        raise HTTPException(404)
    return Response(
        content=path.read_bytes(),
        media_type=resume.mime,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(resume.original_name)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{resume_id}/extraction", response_model=ExtractionOut)
def get_extraction(
    resume_id: uuid.UUID, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    resume = svc.get_own(db, user, resume_id)
    return svc.extraction_out(db, user, resume, svc.extraction_of(db, resume))


@router.post("/{resume_id}/apply", response_model=CandidateProfileOut)
def apply(
    resume_id: uuid.UUID,
    body: ApplyIn,
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
):
    resume = svc.get_own(db, user, resume_id)
    out = svc.apply_extraction(db, user, resume, body)
    db.commit()
    return out


@router.post("/{resume_id}/discard", status_code=204)
def discard(resume_id: uuid.UUID, user: User = Depends(candidate), db: Session = Depends(get_db)):
    svc.discard_extraction(db, svc.get_own(db, user, resume_id))
    db.commit()
    return Response(status_code=204)
