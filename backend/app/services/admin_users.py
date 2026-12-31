"""Admin user and company management.

Rules: nobody acts on their own account; super admins cannot be changed from the console (the
CLI manages them); acting on an administrator needs `admins.manage` (super admin only)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.permissions import has_permission
from app.models import (
    AuditLog,
    Company,
    EmployerProfile,
    Job,
    JobSource,
    JobStatus,
    Role,
    User,
    UserRole,
    UserStatus,
    VerificationStatus,
)
from app.services import auth as auth_svc
from app.services.company import unique_company_slug
from app.services.employer_jobs import set_company_status

ADMIN_ROLES = {Role.admin.value, Role.super_admin.value}


class AdminUserError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AdminUserError(404, "not_found", "User not found.")
    return user


def guard(actor: User, target: User, *, admin_action: bool = False) -> None:
    """Refuse an action the actor may not take on this account."""
    if actor.id == target.id:
        raise AdminUserError(403, "self_action", "You cannot do this to your own account.")
    if Role.super_admin.value in target.role_names:
        raise AdminUserError(
            403, "protected_account", "Super administrators are managed with the command line."
        )
    needs_super = admin_action or bool(ADMIN_ROLES & target.role_names)
    if needs_super and not has_permission(actor, "admins.manage"):
        raise AdminUserError(
            403, "forbidden", "Only a super administrator can manage administrators."
        )


def search_users(
    db: Session,
    *,
    q: str | None,
    role: Role | None,
    status: UserStatus | None,
    page: int,
    size: int,
) -> tuple[list[User], int]:
    stmt = select(User)
    if q:
        stmt = stmt.where(
            or_(
                User.email.ilike(_like(q), escape="\\"), User.full_name.ilike(_like(q), escape="\\")
            )
        )
    if role:
        stmt = stmt.where(User.id.in_(select(UserRole.user_id).where(UserRole.role == role)))
    if status:
        stmt = stmt.where(User.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        db.scalars(
            stmt.order_by(User.created_at.desc(), User.id).offset((page - 1) * size).limit(size)
        )
        .unique()
        .all()
    )
    return rows, total


def user_row(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "roles": sorted(user.role_names),
        "status": str(user.status),
        "email_verified": user.email_verified_at is not None,
        "mfa_enabled": user.mfa_enabled_at is not None,
        "created_at": user.created_at,
    }


def user_detail(db: Session, user: User) -> dict:
    """The person's record and their audit history (things they did and things done to them)."""
    history = db.scalars(
        select(AuditLog)
        .where(
            or_(
                AuditLog.actor_id == user.id,
                (AuditLog.target_type == "user") & (AuditLog.target_id == str(user.id)),
            )
        )
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    ).all()
    employer = db.get(EmployerProfile, user.id)
    company = db.get(Company, employer.company_id) if employer else None
    return {
        "user": user_row(user)
        | {"preferred_locale": user.preferred_locale, "deleted_at": user.deleted_at},
        "company": None
        if company is None
        else {"id": str(company.id), "name": company.name, "is_owner": employer.is_owner},
        "audit": [
            {
                "action": a.action,
                "actor_id": str(a.actor_id) if a.actor_id else None,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "details": a.details,
                "created_at": a.created_at,
            }
            for a in history
        ],
    }


def suspend(db: Session, actor: User, target: User) -> None:
    guard(actor, target)
    if target.status != UserStatus.active:
        raise AdminUserError(409, "invalid_transition", "Only an active account can be suspended.")
    target.status = UserStatus.suspended
    auth_svc.revoke_all_sessions(db, target)


def reactivate(actor: User, target: User) -> None:
    guard(actor, target)
    if target.status != UserStatus.suspended:
        raise AdminUserError(
            409, "invalid_transition", "Only a suspended account can be reactivated."
        )
    target.status = UserStatus.active


def verify_email(actor: User, target: User) -> None:
    guard(actor, target)
    if target.status == UserStatus.deleted:
        raise AdminUserError(409, "invalid_transition", "This account is deleted.")
    if target.email_verified_at is None:
        target.email_verified_at = datetime.now(UTC)


def _hand_on_ownership(db: Session, user: User) -> None:
    """Deleting a company's last owner makes its longest-standing member the owner."""
    profile = db.get(EmployerProfile, user.id)
    if profile is None or not profile.is_owner:
        return
    others = db.scalars(
        select(EmployerProfile)
        .where(EmployerProfile.company_id == profile.company_id, EmployerProfile.user_id != user.id)
        .order_by(EmployerProfile.created_at)
    ).all()
    if others and not any(p.is_owner for p in others):
        others[0].is_owner = True


def delete(db: Session, actor: User, target: User) -> list[str]:
    guard(actor, target)
    if target.status == UserStatus.deleted:
        raise AdminUserError(409, "invalid_transition", "This account is already deleted.")
    _hand_on_ownership(db, target)
    keys = auth_svc.delete_account(db, target)
    for row in list(target.roles):
        if row.role.value in ADMIN_ROLES:
            target.roles.remove(row)
            db.delete(row)
    return keys


def grant_admin(db: Session, actor: User, target: User) -> None:
    guard(actor, target, admin_action=True)
    if target.status != UserStatus.active:
        raise AdminUserError(409, "invalid_transition", "Only an active account can be an admin.")
    if Role.admin.value not in target.role_names:
        target.roles.append(UserRole(role=Role.admin))
    db.flush()


def revoke_admin(db: Session, actor: User, target: User) -> None:
    guard(actor, target, admin_action=True)
    if Role.admin.value not in target.role_names:
        raise AdminUserError(409, "not_admin", "This person is not an administrator.")
    for row in list(target.roles):
        if row.role == Role.admin:
            target.roles.remove(row)
            db.delete(row)
    auth_svc.revoke_all_sessions(db, target)  # an admin session must not outlive the role
    db.flush()


def reset_mfa(db: Session, actor: User, target: User) -> None:
    guard(actor, target, admin_action=True)
    if Role.admin.value not in target.role_names:
        raise AdminUserError(409, "not_admin", "This person is not an administrator.")
    target.mfa_secret = None
    target.mfa_enabled_at = None
    auth_svc.revoke_all_sessions(db, target)


# -- companies ----------------------------------------------------------------------------------


def get_company(db: Session, company_id: uuid.UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise AdminUserError(404, "not_found", "Company not found.")
    return company


def search_companies(
    db: Session, *, q: str | None, status: VerificationStatus | None, page: int, size: int
) -> tuple[list[Company], int]:
    stmt = select(Company)
    if q:
        stmt = stmt.where(
            or_(
                Company.name.ilike(_like(q), escape="\\"), Company.slug.ilike(_like(q), escape="\\")
            )
        )
    if status:
        stmt = stmt.where(Company.verification_status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Company.created_at.desc(), Company.id).offset((page - 1) * size).limit(size)
    ).all()
    return list(rows), total


def company_row(db: Session, company: Company) -> dict:
    open_jobs = db.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.company_id == company.id, Job.status.in_((JobStatus.active, JobStatus.verified)))
    )
    return {
        "id": str(company.id),
        "slug": company.slug,
        "name": company.name,
        "website": company.website,
        "industry": company.industry,
        "country": company.country,
        "city": company.city,
        "description": company.description,
        "verification_status": str(company.verification_status),
        "open_jobs": open_jobs or 0,
        "created_at": company.created_at,
    }


def company_detail(db: Session, company: Company) -> dict:
    jobs = db.scalars(
        select(Job)
        .where(Job.company_id == company.id)
        .order_by(Job.first_discovered_at.desc())
        .limit(200)
    ).unique()
    sources = db.scalars(
        select(JobSource).where(
            JobSource.id.in_(
                select(Job.source_id).where(
                    Job.company_id == company.id, Job.source_id.is_not(None)
                )
            )
        )
    ).all()
    team = db.execute(
        select(EmployerProfile, User)
        .join(User, User.id == EmployerProfile.user_id)
        .where(EmployerProfile.company_id == company.id)
    ).all()
    return {
        "company": company_row(db, company),
        "vacancies": [
            {
                "id": str(j.id),
                "slug": j.slug,
                "title": j.title,
                "status": str(j.status),
                "origin": j.origin,
                "published_at": j.published_at,
            }
            for j in jobs
        ],
        "sources": [
            {"id": str(s.id), "kind": str(s.kind), "identifier": s.identifier, "enabled": s.enabled}
            for s in sources
        ],
        "team": [
            {
                "user_id": str(u.id),
                "email": u.email,
                "name": p.recruiter_name,
                "is_owner": p.is_owner,
            }
            for p, u in team
        ],
    }


def create_company(db: Session, actor: User, fields: dict) -> Company:
    company = Company(
        slug=unique_company_slug(db, fields["name"]),
        created_by=actor.id,
        verification_status=VerificationStatus.unverified,
        **fields,
    )
    db.add(company)
    db.flush()
    return company


def update_company(db: Session, company: Company, changes: dict, fetch) -> None:
    status = changes.pop("verification_status", None)
    for key, value in changes.items():
        setattr(company, key, value)
    db.flush()
    if status is not None and VerificationStatus(status) != company.verification_status:
        set_company_status(db, company, VerificationStatus(status), fetch=fetch)
