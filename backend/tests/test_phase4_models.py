from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import EmployerProfile, JobPageView, JobStatus, RecruiterInvite, User
from tests.factories import make_company, make_job


def test_job_defaults_and_new_statuses(db):
    job = make_job(db)
    db.refresh(job)
    assert job.origin == "discovery" and job.created_by is None and job.expires_at is None
    job.status, job.status_before_delete = JobStatus.deleted, JobStatus.active
    db.flush()
    draft = make_job(db, status="draft", origin="employer")
    db.refresh(draft)
    assert draft.status == JobStatus.draft and draft.origin == "employer"


def test_employer_profile_owner_flag(db):
    company = make_company(db)
    user = User(email="emp@example.com", password_hash="x", full_name="Emp")
    db.add(user)
    db.flush()
    profile = EmployerProfile(
        user_id=user.id,
        company_id=company.id,
        recruiter_name="Emp",
        company_email="emp@example.com",
    )
    db.add(profile)
    db.flush()
    db.refresh(profile)
    assert profile.is_owner is False


def test_invite_token_unique(db):
    company = make_company(db)
    for _ in range(2):
        db.add(
            RecruiterInvite(
                company_id=company.id,
                email="r@example.com",
                token_hash="h" * 64,
                expires_at=datetime.now(UTC) + timedelta(days=7),
            )
        )
    with pytest.raises(IntegrityError):
        db.flush()


def test_page_view_key(db):
    job = make_job(db)
    db.add(JobPageView(job_id=job.id, day=date(2026, 12, 17), views=3))
    db.flush()
    db.add(JobPageView(job_id=job.id, day=date(2026, 12, 17), views=1))
    with pytest.raises(IntegrityError):
        db.flush()


def test_user_mfa_enabled_at(db):
    user = User(
        email="a@example.com", password_hash="x", full_name="A", mfa_enabled_at=datetime.now(UTC)
    )
    db.add(user)
    db.flush()
    assert user.mfa_enabled_at is not None
