import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    CandidateProfile,
    EmailNotification,
    JobAlert,
    JobApplication,
    JobView,
    NotificationJob,
    NotificationPreference,
    Resume,
    ResumeExtraction,
    SavedJob,
    User,
)
from app.services.auth import delete_account
from tests.factories import make_job


def make_user(db, email="cand@example.com"):
    user = User(email=email, password_hash="x", full_name="Cand Idate")
    db.add(user)
    db.flush()
    return user


def test_unique_saved_job(db):
    user, job = make_user(db), make_job(db)
    db.add(SavedJob(user_id=user.id, job_id=job.id))
    db.flush()
    db.add(SavedJob(user_id=user.id, job_id=job.id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_application_unique_per_job(db):
    user, job = make_user(db), make_job(db)
    db.add(JobApplication(user_id=user.id, job_id=job.id, status="applied"))
    db.flush()
    db.add(JobApplication(user_id=user.id, job_id=job.id, status="offer"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_dedupe_key_unique(db):
    user = make_user(db)
    for _ in range(2):
        db.add(
            EmailNotification(
                user_id=user.id,
                email=user.email,
                kind="digest_weekly",
                locale="en",
                context={},
                dedupe_key="digest:x:2026-12-14",
            )
        )
    with pytest.raises(IntegrityError):
        db.flush()


def test_preferences_default_opt_in(db):
    user = make_user(db)
    prefs = NotificationPreference(user_id=user.id)
    db.add(prefs)
    db.flush()
    db.refresh(prefs)
    assert prefs.digest == "off" and prefs.reminders is False and prefs.alert_default == "daily"


def test_profile_has_projects(db):
    user = make_user(db)
    profile = CandidateProfile(user_id=user.id, projects=[{"name": "Orbit", "description": "x"}])
    db.add(profile)
    db.flush()
    db.refresh(profile)
    assert profile.projects[0]["name"] == "Orbit"


def test_delete_account_removes_candidate_data(db):
    user, job = make_user(db), make_job(db)
    resume = Resume(
        user_id=user.id,
        file_key="a" * 32 + ".pdf",
        original_name="cv.pdf",
        mime="application/pdf",
        size_bytes=10,
        scan_status="clean",
        is_primary=True,
    )
    db.add(resume)
    db.flush()
    note = EmailNotification(
        user_id=user.id,
        email=user.email,
        kind="job_alert",
        locale="en",
        context={},
        dedupe_key="alert:1:x",
    )
    db.add_all(
        [
            ResumeExtraction(resume_id=resume.id, fields={}, sources={}),
            SavedJob(user_id=user.id, job_id=job.id),
            JobView(user_id=user.id, job_id=job.id),
            JobApplication(user_id=user.id, job_id=job.id, status="applied"),
            JobAlert(user_id=user.id, name="Python", query={}, frequency="daily"),
            NotificationPreference(user_id=user.id),
            note,
        ]
    )
    db.flush()
    db.add(NotificationJob(user_id=user.id, job_id=job.id, notification_id=note.id))
    db.flush()

    keys = delete_account(db, user)
    db.flush()
    assert resume.file_key in keys
    for model in (
        Resume,
        SavedJob,
        JobView,
        JobApplication,
        JobAlert,
        NotificationPreference,
        NotificationJob,
    ):
        assert (
            db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id)) == 0
        )
    assert db.scalar(select(func.count()).select_from(ResumeExtraction)) == 0
    assert (
        db.scalar(
            select(func.count())
            .select_from(EmailNotification)
            .where(EmailNotification.user_id == user.id, EmailNotification.status == "queued")
        )
        == 0
    )


def test_scan_not_required_only_in_dev_and_test(monkeypatch):
    from app.core.config import Settings

    base = {"SECRET_KEY": "k" * 40, "DATABASE_URL": "postgresql+psycopg://x/y"}
    assert Settings(ENV="test", RESUME_SCAN_REQUIRED=False, **base).RESUME_SCAN_REQUIRED is False
    with pytest.raises(ValueError):
        Settings(ENV="production", RESUME_SCAN_REQUIRED=False, **base)


def test_delete_account_anonymises_sent_email_records(db):
    user = make_user(db, email="real.person@example.com")
    db.add(
        EmailNotification(
            user_id=user.id,
            email=user.email,
            kind="job_alert",
            locale="en",
            status="sent",
            context={
                "_name": "Real Person",
                "alert": "Nurse jobs in Leeds",
                "jobs": [{"title": "x"}],
            },
            dedupe_key="alert:sent:1",
        )
    )
    db.flush()
    delete_account(db, user)
    db.flush()
    row = db.scalar(select(EmailNotification).where(EmailNotification.dedupe_key == "alert:sent:1"))
    assert row.email == user.email and "real.person" not in row.email  # the placeholder
    assert row.context == {}
