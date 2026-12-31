from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_roles
from app.core.db import get_db
from app.models import Company, EmployerProfile, User
from app.schemas.company import EmployerProfileIn, EmployerProfileOut
from app.services import company as svc
from app.services.audit import audit
from app.services.uploads import delete_media, store_image

router = APIRouter(prefix="/employer", tags=["employer"])
employer = require_roles("employer")


OWNER_ONLY = {"code": "owner_only", "message": "Only a company owner can change the company."}


def _company_changed(company: Company, body: EmployerProfileIn) -> bool:
    current = {
        "company_name": company.name,
        "company_website": company.website,
        "industry": company.industry,
        "country": company.country,
        "city": company.city,
        "description": company.description,
    }
    return any((getattr(body, k) or None) != (v or None) for k, v in current.items())


def _profile_or_404(db: Session, user: User) -> EmployerProfile:
    profile = db.get(EmployerProfile, user.id)
    if profile is None:
        raise HTTPException(
            404, detail={"code": "no_employer_profile", "message": "Set up your company first."}
        )
    return profile


@router.get("/profile", response_model=EmployerProfileOut)
def get_profile(user: User = Depends(employer), db: Session = Depends(get_db)):
    return svc.employer_out(db, _profile_or_404(db, user))


@router.put("/profile", response_model=EmployerProfileOut)
def put_profile(
    body: EmployerProfileIn,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    existing = db.get(EmployerProfile, user.id)
    created = existing is None
    if existing is not None and not existing.is_owner:
        if _company_changed(db.get(Company, existing.company_id), body):
            raise HTTPException(403, detail=OWNER_ONLY)
    profile = svc.upsert_employer_profile(db, user, body)
    if created:
        audit(
            db,
            "company.create",
            actor_id=user.id,
            target_type="company",
            target_id=str(profile.company_id),
            ip=client_ip(request),
        )
    db.commit()
    return svc.employer_out(db, profile)


@router.post("/company/logo", response_model=EmployerProfileOut)
def upload_logo(
    file: UploadFile = File(...), user: User = Depends(employer), db: Session = Depends(get_db)
):
    profile = _profile_or_404(db, user)
    if not profile.is_owner:
        raise HTTPException(403, detail=OWNER_ONLY)
    company = db.get(Company, profile.company_id)
    key = store_image(file)
    old, company.logo_key = company.logo_key, key
    db.commit()
    delete_media(old)
    return svc.employer_out(db, profile)
