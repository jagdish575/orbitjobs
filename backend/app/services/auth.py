"""Account lifecycle: registration, verification, sessions, password reset, deletion."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import hash_password, hash_token, needs_rehash, new_token, verify_password
from app.models import (
    AuthToken,
    CandidateProfile,
    EmployerProfile,
    Role,
    TokenPurpose,
    User,
    UserRole,
    UserSession,
    UserStatus,
)

SESSION_TTL = timedelta(days=14)
ADMIN_SESSION_TTL = timedelta(hours=8)
TOKEN_TTL = {
    TokenPurpose.verify_email: timedelta(hours=48),
    TokenPurpose.reset_password: timedelta(minutes=60),
}
# A real hash of a random string, so unknown emails cost the same time as known ones.
_DUMMY_HASH = hash_password("dummy-password-for-timing-equalisation")


class AuthError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Registration:
    user: User
    created: bool
    verify_token: str | None


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email, User.deleted_at.is_(None)))


def register(
    db: Session, *, email: str, password: str, full_name: str, role: str, locale: str
) -> Registration:
    # Hash on every path so response time doesn't reveal whether the account exists.
    password_hash = hash_password(password)
    existing = find_user(db, email)
    if existing:
        return Registration(user=existing, created=False, verify_token=None)
    user = User(
        email=email,
        password_hash=password_hash,
        full_name=full_name,
        preferred_locale=locale,
    )
    user.roles.append(UserRole(role=Role(role)))
    db.add(user)
    db.flush()
    return Registration(
        user=user, created=True, verify_token=issue_token(db, user, TokenPurpose.verify_email)
    )


def issue_token(db: Session, user: User, purpose: TokenPurpose) -> str:
    raw, hashed = new_token()
    db.add(
        AuthToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hashed,
            created_at=now(),
            expires_at=now() + TOKEN_TTL[purpose],
        )
    )
    db.flush()
    return raw


def consume_token(db: Session, raw: str, purpose: TokenPurpose) -> User:
    row = db.scalar(
        select(AuthToken)
        .where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose)
        .with_for_update()
    )
    if row is None or row.used_at is not None or row.expires_at <= now():
        raise AuthError("invalid_token")
    user = db.get(User, row.user_id)
    if user is None or user.status != UserStatus.active:
        raise AuthError("invalid_token")
    row.used_at = now()
    # One live token per purpose: using one invalidates its siblings.
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None)
        )
        .values(used_at=now())
    )
    return user


def verify_email(db: Session, raw: str) -> User:
    user = consume_token(db, raw, TokenPurpose.verify_email)
    if user.email_verified_at is None:
        user.email_verified_at = now()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = find_user(db, email)
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise AuthError("invalid_credentials")
    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        raise AuthError("invalid_credentials")
    if user.status != UserStatus.active:
        raise AuthError("suspended")
    user.failed_login_count = 0
    user.locked_until = None
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


def create_session(
    db: Session, user: User, *, ip: str | None, user_agent: str | None, admin: bool = False
) -> str:
    raw, hashed = new_token()
    ttl = ADMIN_SESSION_TTL if admin else SESSION_TTL
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hashed,
            ip=ip,
            user_agent=(user_agent or "")[:400],
            is_admin_session=admin,
            expires_at=now() + ttl,
        )
    )
    db.flush()
    return raw


def resolve_session(db: Session, raw: str | None) -> User | None:
    if not raw:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw)))
    if session is None or session.revoked_at or session.expires_at <= now():
        return None
    user = db.get(User, session.user_id)
    if user is None or user.status != UserStatus.active or user.deleted_at:
        return None
    return user


def revoke_session(db: Session, raw: str | None) -> None:
    if raw:
        db.execute(
            update(UserSession)
            .where(UserSession.token_hash == hash_token(raw))
            .values(revoked_at=now())
        )


def revoke_all_sessions(db: Session, user: User) -> None:
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now())
    )


def reset_password(db: Session, raw: str, new_password: str) -> User:
    user = consume_token(db, raw, TokenPurpose.reset_password)
    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    revoke_all_sessions(db, user)
    return user


def onboarding_complete(db: Session, user: User) -> bool:
    candidate = select(CandidateProfile.id).where(CandidateProfile.user_id == user.id)
    employer = select(EmployerProfile.user_id).where(EmployerProfile.user_id == user.id)
    return bool(db.scalar(candidate) or db.scalar(employer))


def _delete_candidate_data(db: Session, user: User) -> list[str]:
    """Remove every Phase 3 row for the user and return resume file keys to delete from disk.
    The user row itself stays (soft delete), so cascades never fire on their own."""
    from sqlalchemy import delete

    from app.models import (
        EmailNotification,
        JobAlert,
        JobApplication,
        JobView,
        NotificationJob,
        NotificationPreference,
        Resume,
        SavedJob,
    )

    keys = list(db.scalars(select(Resume.file_key).where(Resume.user_id == user.id)))
    for model in (
        NotificationJob,
        Resume,  # extractions cascade from resumes
        SavedJob,
        JobView,
        JobApplication,
        JobAlert,
        NotificationPreference,
    ):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(
        delete(EmailNotification).where(
            EmailNotification.user_id == user.id, EmailNotification.status == "queued"
        )
    )
    # Records of emails already sent keep only their type, status and dates: no address, name,
    # alert name or job list.
    db.execute(
        update(EmailNotification)
        .where(EmailNotification.user_id == user.id)
        .values(email=f"deleted+{user.id}@invalid", context={})
    )
    return keys


def delete_account(db: Session, user: User) -> list[str]:
    """Soft-delete with PII removal. The row stays so audit logs keep a valid actor id."""
    revoke_all_sessions(db, user)
    media_keys: list[str] = []
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile:
        if profile.photo_key:
            media_keys.append(profile.photo_key)
        db.delete(profile)
    employer = db.get(EmployerProfile, user.id)
    if employer:
        db.delete(employer)
    media_keys.extend(_delete_candidate_data(db, user))
    user.email = f"deleted+{user.id}@invalid"
    user.full_name = "Deleted user"
    user.password_hash = "!"  # noqa: S105  (unusable hash: no password can match)
    user.mfa_secret = None
    user.status = UserStatus.deleted
    user.deleted_at = now()
    return media_keys
