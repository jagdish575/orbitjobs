"""Admin console routes (Phase 4). Every route checks a permission on the server; every change
is audited."""

import uuid
from datetime import date
from typing import Annotated, Literal

import redis
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.alerts import preferences as alert_preferences
from app.api.deps import client_ip, require_permission
from app.core.db import get_db
from app.core.email import TEMPLATES
from app.core.locales import SUPPORTED_LOCALES
from app.core.redis import get_redis
from app.models import EmailSuppression, JobStatus, Role, User, UserStatus, VerificationStatus
from app.resume.storage import delete_resume_file
from app.schemas.alerts import PreferencesIO, PreferencesPatch
from app.schemas.common import Country, Currency, OptionalUrl
from app.schemas.employer_jobs import MIN_DESCRIPTION, Line, _apply_url, _text
from app.services import admin_jobs as svc
from app.services import admin_system as system_svc
from app.services import admin_users as users_svc
from app.services.audit import audit
from app.services.employer_jobs import get_apply_fetch
from app.services.uploads import delete_media

router = APIRouter(prefix="/admin", tags=["admin-console"])
moderate = require_permission("jobs.moderate")


def _fail(err: svc.AdminJobError):
    raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None


def _min_description(v: str) -> str:
    if len(v) < MIN_DESCRIPTION:
        raise ValueError(f"Write a description of at least {MIN_DESCRIPTION} characters.")
    return v


class JobPatch(BaseModel):
    """Fields an admin may correct. Status changes go through the action routes."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: Annotated[str, AfterValidator(_text), AfterValidator(_min_description)] | None = (
        Field(default=None, max_length=20_000)
    )
    location_text: Line = Field(default=None, max_length=200)
    country: Country = None
    city: Line = Field(default=None, max_length=120)
    workplace_type: Literal["onsite", "hybrid", "remote"] | None = None
    employment_type: (
        Literal["full_time", "part_time", "contract", "internship", "temporary"] | None
    ) = None
    experience_min: int | None = Field(default=None, ge=0, le=60)
    experience_max: int | None = Field(default=None, ge=0, le=60)
    salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_max: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_currency: Currency = None
    salary_period: Literal["year", "month", "hour"] | None = None
    application_url: Annotated[str, AfterValidator(_apply_url)] | None = Field(
        default=None, max_length=2000
    )
    category: str | None = Field(default=None, max_length=80)


class RejectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


@router.get("/overview")
def get_overview(
    _: User = Depends(require_permission("overview.view")), db: Session = Depends(get_db)
):
    return svc.overview(db)


@router.get("/jobs")
def list_jobs(
    q: str | None = Query(None, max_length=200),
    status: JobStatus | None = None,
    origin: Literal["discovery", "employer"] | None = None,
    company: str | None = Query(None, max_length=220),
    source_id: uuid.UUID | None = None,
    date_from: date | None = Query(None, alias="from"),
    date_to: date | None = Query(None, alias="to"),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    rows, total = svc.search(
        db,
        q=q,
        status=status,
        origin=origin,
        company=company,
        source_id=source_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [svc.job_row(j) for j in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _job(db: Session, job_id: uuid.UUID):
    try:
        return svc.job_or_404(db, job_id)
    except svc.AdminJobError as err:
        _fail(err)


@router.get("/jobs/{job_id}")
def get_job(job_id: uuid.UUID, _: User = Depends(moderate), db: Session = Depends(get_db)):
    return svc.detail(db, _job(db, job_id))


def _audit(db, request, user, action, job, **details):
    audit(
        db,
        action,
        actor_id=user.id,
        target_type="job",
        target_id=str(job.id),
        ip=client_ip(request),
        status=str(job.status),
        **details,
    )


@router.patch("/jobs/{job_id}")
def patch_job(
    job_id: uuid.UUID,
    body: JobPatch,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    job = _job(db, job_id)
    changes = body.model_dump(exclude_unset=True)
    try:
        svc.update(db, job, changes)
    except svc.AdminJobError as err:  # raised before the job is changed
        _fail(err)
    _audit(db, request, user, "job.update", job, fields=sorted(changes))
    db.commit()
    return svc.job_full(job)


def _action(name: str, fn):
    def endpoint(
        job_id: uuid.UUID,
        request: Request,
        user: User = Depends(moderate),
        db: Session = Depends(get_db),
    ):
        job = _job(db, job_id)
        try:
            fn(job)
        except svc.AdminJobError as err:
            _fail(err)
        _audit(db, request, user, f"job.{name}", job)
        db.commit()
        return svc.job_row(job)

    endpoint.__name__ = f"job_{name}"
    router.add_api_route(f"/jobs/{{job_id}}/{name}", endpoint, methods=["POST"], name=f"job_{name}")


for _name, _fn in (
    ("approve", svc.approve),
    ("expire", svc.expire),
    ("delete", svc.delete),
    ("restore", svc.restore),
):
    _action(_name, _fn)


@router.post("/jobs/{job_id}/reject")
def reject_job(
    job_id: uuid.UUID,
    body: RejectIn,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    job = _job(db, job_id)
    try:
        svc.reject(job)
    except svc.AdminJobError as err:
        _fail(err)
    _audit(db, request, user, "job.reject", job, reason=body.reason)
    db.commit()
    return svc.job_row(job)


@router.post("/jobs/{job_id}/reverify")
def reverify_job(
    job_id: uuid.UUID,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
    fetch=Depends(get_apply_fetch),
):
    job = _job(db, job_id)
    try:
        outcome = svc.reverify(db, job, fetch)
    except svc.AdminJobError as err:
        _fail(err)
    _audit(db, request, user, "job.reverify", job, outcome=outcome)
    db.commit()
    return svc.job_row(job) | {"outcome": outcome}


# -- users ---------------------------------------------------------------------------------------

manage_users = require_permission("users.manage")
manage_companies = require_permission("companies.manage")


def _user_fail(err: users_svc.AdminUserError):
    raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None


class ReasonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


@router.get("/users")
def list_users(
    q: str | None = Query(None, max_length=200),
    role: Role | None = None,
    status: UserStatus | None = None,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(manage_users),
    db: Session = Depends(get_db),
):
    rows, total = users_svc.search_users(
        db, q=q, role=role, status=status, page=page, size=page_size
    )
    return {
        "items": [users_svc.user_row(u) for u in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _target(db: Session, user_id: uuid.UUID) -> User:
    try:
        return users_svc.get_user(db, user_id)
    except users_svc.AdminUserError as err:
        _user_fail(err)


@router.get("/users/{user_id}")
def get_user(
    user_id: uuid.UUID,
    request: Request,
    actor: User = Depends(manage_users),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    out = users_svc.user_detail(db, target)
    # Looking at one person's details is itself recorded.
    audit(
        db,
        "user.view",
        actor_id=actor.id,
        target_type="user",
        target_id=str(target.id),
        ip=client_ip(request),
    )
    db.commit()
    return out


def _user_audit(db, request, actor, action, target, **details):
    audit(
        db,
        action,
        actor_id=actor.id,
        target_type="user",
        target_id=str(target.id),
        ip=client_ip(request),
        **details,
    )


@router.post("/users/{user_id}/suspend")
def suspend_user(
    user_id: uuid.UUID,
    body: ReasonIn,
    request: Request,
    actor: User = Depends(manage_users),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    try:
        users_svc.suspend(db, actor, target)
    except users_svc.AdminUserError as err:
        _user_fail(err)
    _user_audit(db, request, actor, "user.suspend", target, reason=body.reason)
    db.commit()
    return users_svc.user_row(target)


@router.post("/users/{user_id}/delete")
def delete_user(
    user_id: uuid.UUID,
    body: ReasonIn,
    request: Request,
    actor: User = Depends(manage_users),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    try:
        keys = users_svc.delete(db, actor, target)
    except users_svc.AdminUserError as err:
        _user_fail(err)
    _user_audit(db, request, actor, "user.delete", target, reason=body.reason)
    db.commit()
    for key in keys:
        delete_media(key)
        delete_resume_file(key)
    return users_svc.user_row(target)


def _user_action(path: str, action: str, fn, permission: str = "users.manage"):
    def endpoint(
        user_id: uuid.UUID,
        request: Request,
        actor: User = Depends(require_permission(permission)),
        db: Session = Depends(get_db),
    ):
        target = _target(db, user_id)
        try:
            fn(db, actor, target)
        except users_svc.AdminUserError as err:
            _user_fail(err)
        _user_audit(db, request, actor, action, target)
        db.commit()
        db.refresh(target)
        return users_svc.user_row(target)

    endpoint.__name__ = f"user_{path.replace('-', '_')}"
    router.add_api_route(
        f"/users/{{user_id}}/{path}", endpoint, methods=["POST"], name=endpoint.__name__
    )


_user_action("reactivate", "user.reactivate", lambda db, a, t: users_svc.reactivate(a, t))
_user_action("verify-email", "user.verify_email", lambda db, a, t: users_svc.verify_email(a, t))
_user_action("grant-admin", "admin.grant", users_svc.grant_admin, "admins.manage")
_user_action("revoke-admin", "admin.revoke", users_svc.revoke_admin, "admins.manage")
_user_action("reset-mfa", "admin.mfa_reset", users_svc.reset_mfa, "admins.manage")


# -- companies -----------------------------------------------------------------------------------


class CompanyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    website: OptionalUrl = None
    industry: Line = Field(default=None, max_length=120)
    country: Country = None
    city: Line = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)


class CompanyPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    website: OptionalUrl = None
    industry: Line = Field(default=None, max_length=120)
    country: Country = None
    city: Line = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    verification_status: VerificationStatus | None = None


def _company(db: Session, company_id: uuid.UUID):
    try:
        return users_svc.get_company(db, company_id)
    except users_svc.AdminUserError as err:
        _user_fail(err)


@router.get("/companies")
def list_companies(
    q: str | None = Query(None, max_length=200),
    status: VerificationStatus | None = None,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(manage_companies),
    db: Session = Depends(get_db),
):
    rows, total = users_svc.search_companies(db, q=q, status=status, page=page, size=page_size)
    return {
        "items": [users_svc.company_row(db, c) for c in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/companies", status_code=201)
def create_company(
    body: CompanyIn,
    request: Request,
    actor: User = Depends(manage_companies),
    db: Session = Depends(get_db),
):
    company = users_svc.create_company(db, actor, body.model_dump())
    audit(
        db,
        "company.create",
        actor_id=actor.id,
        target_type="company",
        target_id=str(company.id),
        ip=client_ip(request),
        source="admin",
    )
    db.commit()
    return users_svc.company_row(db, company)


@router.get("/companies/{company_id}")
def get_company(
    company_id: uuid.UUID, _: User = Depends(manage_companies), db: Session = Depends(get_db)
):
    return users_svc.company_detail(db, _company(db, company_id))


@router.patch("/companies/{company_id}")
def patch_company(
    company_id: uuid.UUID,
    body: CompanyPatch,
    request: Request,
    actor: User = Depends(manage_companies),
    db: Session = Depends(get_db),
    fetch=Depends(get_apply_fetch),
):
    company = _company(db, company_id)
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is None:
        raise HTTPException(422, detail={"code": "name_required", "message": "Enter a name."})
    users_svc.update_company(db, company, dict(changes), fetch)
    audit(
        db,
        "company.update",
        actor_id=actor.id,
        target_type="company",
        target_id=str(company.id),
        ip=client_ip(request),
        fields=sorted(changes),
        status=str(company.verification_status),
    )
    db.commit()
    return users_svc.company_row(db, company)


# -- email, system, audit ------------------------------------------------------------------------

email_view = require_permission("email.view")
email_manage = require_permission("email.manage")


@router.get("/email/notifications")
def email_notifications(
    kind: str | None = Query(None, max_length=30),
    status: Literal["queued", "sent", "failed", "suppressed", "skipped"] | None = None,
    email: str | None = Query(None, max_length=254),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(email_view),
    db: Session = Depends(get_db),
):
    items, total = system_svc.notifications(
        db, kind=kind, status=status, email=email, page=page, size=page_size
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/email/suppressions")
def email_suppressions(
    email: str | None = Query(None, max_length=254),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(email_view),
    db: Session = Depends(get_db),
):
    items, total = system_svc.suppressions(db, email=email, page=page, size=page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.delete("/email/suppressions/{suppression_id}", status_code=204)
def lift_suppression(
    suppression_id: uuid.UUID,
    request: Request,
    actor: User = Depends(email_manage),
    db: Session = Depends(get_db),
):
    row = db.get(EmailSuppression, suppression_id)
    if row is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Suppression not found."})
    audit(
        db,
        "email.suppression_lift",
        actor_id=actor.id,
        target_type="email_suppression",
        target_id=str(row.id),
        ip=client_ip(request),
        email=row.email,
        reason=row.reason,
    )
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.get("/email/users/{user_id}/preferences", response_model=PreferencesIO)
def user_preferences(
    user_id: uuid.UUID,
    request: Request,
    actor: User = Depends(email_view),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    prefs = alert_preferences(db, target)
    audit(
        db,
        "email.preferences_view",
        actor_id=actor.id,
        target_type="user",
        target_id=str(target.id),
        ip=client_ip(request),
    )
    db.commit()
    return PreferencesIO.model_validate(prefs)


@router.put("/email/users/{user_id}/preferences", response_model=PreferencesIO)
def update_user_preferences(
    user_id: uuid.UUID,
    body: PreferencesPatch,
    request: Request,
    actor: User = Depends(email_manage),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    prefs = alert_preferences(db, target)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(prefs, key, value)
    audit(
        db,
        "email.preferences_update",
        actor_id=actor.id,
        target_type="user",
        target_id=str(target.id),
        ip=client_ip(request),
        changes=changes,
    )
    db.commit()
    return PreferencesIO.model_validate(prefs)


@router.get("/email/templates")
def email_templates(_: User = Depends(email_view)):
    return {"items": system_svc.template_list()}


@router.get("/email/templates/{kind}")
def email_template_preview(
    kind: str, locale: str = Query("en", max_length=10), _: User = Depends(email_view)
):
    if kind not in TEMPLATES:
        raise HTTPException(404, detail={"code": "not_found", "message": "No such template."})
    if locale not in SUPPORTED_LOCALES:
        raise HTTPException(422, detail={"code": "unknown_locale", "message": "Unknown language."})
    return system_svc.preview(kind, locale)


@router.get("/system")
def system_status(
    _: User = Depends(require_permission("system.view")),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
):
    return system_svc.system(db, r)


@router.get("/audit")
def audit_list(
    actor: str | None = Query(None, max_length=254),
    action: str | None = Query(None, max_length=80),
    target_type: str | None = Query(None, max_length=60),
    target_id: str | None = Query(None, max_length=64),
    date_from: date | None = Query(None, alias="from"),
    date_to: date | None = Query(None, alias="to"),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(require_permission("audit.view")),
    db: Session = Depends(get_db),
):
    items, total = system_svc.audit_log(
        db,
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        size=page_size,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
