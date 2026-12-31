import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.api.deps import client_ip, rate_limit, require_roles, require_verified
from app.core.config import get_settings
from app.core.db import get_db
from app.core.email import EmailSender, get_email_sender
from app.core.locales import SUPPORTED_LOCALES
from app.models import EmployerProfile, User
from app.services import team as svc
from app.services.audit import audit

router = APIRouter(prefix="/employer/team", tags=["employer-team"])
employer = require_roles("employer")


class InviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    locale: str | None = Field(default=None, max_length=10)

    @field_validator("email", mode="before")
    @classmethod
    def _norm(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class AcceptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=200)


class MemberOut(BaseModel):
    user_id: uuid.UUID
    name: str
    email: str
    title: str | None
    is_owner: bool


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str
    expires_at: datetime
    created_at: datetime


class TeamOut(BaseModel):
    members: list[MemberOut]
    invites: list[InviteOut]
    is_owner: bool


def _fail(err: svc.TeamError):
    raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None


def _profile(db: Session, user: User) -> EmployerProfile:
    profile = db.get(EmployerProfile, user.id)
    if profile is None:
        raise HTTPException(
            404, detail={"code": "no_employer_profile", "message": "Set up your company first."}
        )
    return profile


def _owner(db: Session, user: User) -> EmployerProfile:
    profile = _profile(db, user)
    if not profile.is_owner:
        raise HTTPException(
            403, detail={"code": "owner_only", "message": "Only a company owner can do this."}
        )
    return profile


def _invite_out(invite) -> InviteOut:
    return InviteOut(
        id=invite.id, email=invite.email, expires_at=invite.expires_at, created_at=invite.created_at
    )


@router.get("", response_model=TeamOut)
def get_team(user: User = Depends(employer), db: Session = Depends(get_db)):
    profile = _profile(db, user)
    members = [
        MemberOut(
            user_id=p.user_id,
            name=p.recruiter_name,
            email=u.email,
            title=p.job_title,
            is_owner=p.is_owner,
        )
        for p, u in svc.members(db, profile.company_id)
    ]
    invites = []
    if profile.is_owner:
        rows = db.scalars(svc.pending_invites(db, profile.company_id).order_by("created_at"))
        invites = [_invite_out(i) for i in rows]
    return TeamOut(members=members, invites=invites, is_owner=profile.is_owner)


@router.post(
    "/invites",
    status_code=201,
    response_model=InviteOut,
    dependencies=[Depends(rate_limit("team-invite", 50, 86400))],
)
def invite(
    body: InviteIn,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_email_sender),
):
    owner = _owner(db, user)
    try:
        row, raw = svc.create_invite(db, owner, body.email)
    except svc.TeamError as err:
        _fail(err)
    company = svc.company_of(db, owner)
    locale = body.locale if body.locale in SUPPORTED_LOCALES else (user.preferred_locale or "en")
    link = f"{get_settings().FRONTEND_ORIGIN}/{locale}/employer/team/accept?token={raw}"
    audit(
        db,
        "team.invite",
        actor_id=user.id,
        target_type="company",
        target_id=str(owner.company_id),
        ip=client_ip(request),
        invite_id=str(row.id),
    )
    db.commit()
    context = {"inviter": owner.recruiter_name, "company": company.name, "link": link}
    background.add_task(mailer.send, row.email, "recruiter_invite", locale, context)
    return _invite_out(row)


@router.delete("/invites/{invite_id}", status_code=204)
def revoke(
    invite_id: uuid.UUID,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    owner = _owner(db, user)
    try:
        svc.revoke_invite(db, owner.company_id, invite_id)
    except svc.TeamError as err:
        _fail(err)
    audit(
        db,
        "team.invite_revoke",
        actor_id=user.id,
        target_type="company",
        target_id=str(owner.company_id),
        ip=client_ip(request),
        invite_id=str(invite_id),
    )
    db.commit()
    return Response(status_code=204)


@router.post("/accept", dependencies=[Depends(rate_limit("team-accept", 20, 3600))])
def accept(
    body: AcceptIn,
    request: Request,
    user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    try:
        profile = svc.accept_invite(db, user, body.token)
    except svc.TeamError as err:
        _fail(err)
    audit(
        db,
        "team.join",
        actor_id=user.id,
        target_type="company",
        target_id=str(profile.company_id),
        ip=client_ip(request),
    )
    db.commit()
    return {"status": "joined", "company": svc.company_of(db, profile).slug}


@router.post("/{user_id}/owner", response_model=MemberOut)
def make_owner(
    user_id: uuid.UUID,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    owner = _owner(db, user)
    try:
        profile = svc.make_owner(db, owner.company_id, user_id)
    except svc.TeamError as err:
        _fail(err)
    audit(
        db,
        "team.make_owner",
        actor_id=user.id,
        target_type="user",
        target_id=str(user_id),
        ip=client_ip(request),
    )
    db.commit()
    member = db.get(User, user_id)
    return MemberOut(
        user_id=profile.user_id,
        name=profile.recruiter_name,
        email=member.email,
        title=profile.job_title,
        is_owner=True,
    )


@router.delete("/{user_id}", status_code=204)
def remove(
    user_id: uuid.UUID,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    owner = _owner(db, user)
    try:
        svc.remove_member(db, owner.company_id, user_id)
    except svc.TeamError as err:
        _fail(err)
    audit(
        db,
        "team.remove",
        actor_id=user.id,
        target_type="user",
        target_id=str(user_id),
        ip=client_ip(request),
    )
    db.commit()
    return Response(status_code=204)
