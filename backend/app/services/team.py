"""A company's hiring team. Owners invite recruiters by email and manage the team; every member
manages the company's jobs. A company always keeps at least one owner."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_token, new_token
from app.models import Company, EmployerProfile, RecruiterInvite, Role, User, UserRole

INVITE_TTL = timedelta(days=7)
MAX_PENDING = 20


class TeamError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _now() -> datetime:
    return datetime.now(UTC)


def pending_invites(db: Session, company_id: uuid.UUID):
    return select(RecruiterInvite).where(
        RecruiterInvite.company_id == company_id,
        RecruiterInvite.accepted_at.is_(None),
        RecruiterInvite.revoked_at.is_(None),
        RecruiterInvite.expires_at > _now(),
    )


def members(db: Session, company_id: uuid.UUID) -> list[tuple[EmployerProfile, User]]:
    return list(
        db.execute(
            select(EmployerProfile, User)
            .join(User, User.id == EmployerProfile.user_id)
            .where(EmployerProfile.company_id == company_id)
            .order_by(EmployerProfile.is_owner.desc(), User.full_name, User.email)
        ).all()
    )


def create_invite(db: Session, owner: EmployerProfile, email: str) -> tuple[RecruiterInvite, str]:
    """Returns the invite and its raw token (only ever sent by email)."""
    email = email.strip().lower()
    member = db.scalar(
        select(User.id)
        .join(EmployerProfile, EmployerProfile.user_id == User.id)
        .where(EmployerProfile.company_id == owner.company_id, User.email == email)
    )
    if member:
        raise TeamError(409, "already_member", "This person is already on your team.")
    # Inviting the same address again replaces the earlier invite.
    for old in db.scalars(
        pending_invites(db, owner.company_id).where(RecruiterInvite.email == email)
    ):
        old.revoked_at = _now()
    db.flush()
    count = db.scalar(
        select(func.count()).select_from(pending_invites(db, owner.company_id).subquery())
    )
    if count >= MAX_PENDING:
        raise TeamError(
            409, "too_many_invites", f"You can have at most {MAX_PENDING} open invitations."
        )
    raw, digest = new_token()
    invite = RecruiterInvite(
        company_id=owner.company_id,
        email=email,
        token_hash=digest,
        invited_by=owner.user_id,
        expires_at=_now() + INVITE_TTL,
    )
    db.add(invite)
    db.flush()
    return invite, raw


def revoke_invite(db: Session, company_id: uuid.UUID, invite_id: uuid.UUID) -> RecruiterInvite:
    invite = db.scalar(pending_invites(db, company_id).where(RecruiterInvite.id == invite_id))
    if invite is None:
        raise TeamError(404, "not_found", "Invitation not found.")
    invite.revoked_at = _now()
    return invite


def accept_invite(db: Session, user: User, raw: str) -> EmployerProfile:
    invite = db.scalar(
        select(RecruiterInvite)
        .where(RecruiterInvite.token_hash == hash_token(raw))
        .with_for_update()
    )
    if (
        invite is None
        or invite.accepted_at is not None
        or invite.revoked_at is not None
        or invite.expires_at <= _now()
    ):
        raise TeamError(400, "invalid_invite", "This invitation is invalid or has expired.")
    if invite.email.lower() != user.email.lower():
        raise TeamError(
            403,
            "invite_email_mismatch",
            "This invitation was sent to a different email address. "
            "Sign in with that address to accept it.",
        )
    if db.get(EmployerProfile, user.id) is not None:
        raise TeamError(
            409, "already_in_company", "Your account already belongs to a company's team."
        )
    profile = EmployerProfile(
        user_id=user.id,
        company_id=invite.company_id,
        recruiter_name=user.full_name or user.email,
        company_email=invite.email,
        is_owner=False,
    )
    db.add(profile)
    if Role.employer.value not in user.role_names:
        user.roles.append(UserRole(role=Role.employer))
    invite.accepted_at = _now()
    db.flush()
    return profile


def _member(db: Session, company_id: uuid.UUID, user_id: uuid.UUID) -> EmployerProfile:
    profile = db.get(EmployerProfile, user_id)
    if profile is None or profile.company_id != company_id:
        raise TeamError(404, "not_found", "Team member not found.")
    return profile


def _owner_count(db: Session, company_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(EmployerProfile)
            .where(EmployerProfile.company_id == company_id, EmployerProfile.is_owner.is_(True))
        )
        or 0
    )


def make_owner(db: Session, company_id: uuid.UUID, user_id: uuid.UUID) -> EmployerProfile:
    profile = _member(db, company_id, user_id)
    profile.is_owner = True
    db.flush()
    return profile


def remove_member(db: Session, company_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Take someone off the team: their employer profile and role go; jobs they posted stay."""
    # Lock the company's profiles so two owners can't remove each other at the same moment.
    db.scalars(
        select(EmployerProfile).where(EmployerProfile.company_id == company_id).with_for_update()
    ).all()
    profile = _member(db, company_id, user_id)
    if profile.is_owner and _owner_count(db, company_id) <= 1:
        raise TeamError(
            409,
            "last_owner",
            "A company needs at least one owner. Make someone else an owner first.",
        )
    user = db.get(User, user_id)
    db.delete(profile)
    for row in list(user.roles):
        if row.role == Role.employer:
            user.roles.remove(row)
            db.delete(row)
    db.flush()


def company_of(db: Session, profile: EmployerProfile) -> Company:
    return db.get(Company, profile.company_id)
