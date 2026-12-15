from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.db import get_db
from app.models import User
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut
from app.services import profile as svc
from app.services.uploads import delete_media, store_image

router = APIRouter(prefix="/candidate", tags=["candidate"])
candidate = require_roles("candidate")


@router.get("/profile", response_model=CandidateProfileOut)
def get_profile(user: User = Depends(candidate), db: Session = Depends(get_db)):
    profile = svc.get_or_create_profile(db, user)
    db.commit()
    return svc.profile_out(profile, user)


@router.put("/profile", response_model=CandidateProfileOut)
def put_profile(body: CandidateProfileIn, user: User = Depends(candidate),
                db: Session = Depends(get_db)):
    profile = svc.get_or_create_profile(db, user)
    svc.update_profile(db, profile, body)
    db.commit()
    db.refresh(profile)
    return svc.profile_out(profile, user)


@router.post("/profile/photo", response_model=CandidateProfileOut)
def upload_photo(file: UploadFile = File(...), user: User = Depends(candidate),
                 db: Session = Depends(get_db)):
    profile = svc.get_or_create_profile(db, user)
    key = store_image(file)
    old, profile.photo_key = profile.photo_key, key
    db.commit()
    delete_media(old)
    return svc.profile_out(profile, user)
