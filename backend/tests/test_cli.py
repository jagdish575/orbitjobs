import pytest
from sqlalchemy import func, select

from app.cli import e2e_fixtures
from app.core.config import get_settings
from app.models import Company, Job


def test_e2e_fixtures_refuse_outside_test_env(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENV", "development")
    with pytest.raises(SystemExit):
        e2e_fixtures(db)
    assert db.scalar(select(func.count()).select_from(Job)) == 0


def test_e2e_fixtures_create_labelled_data(db):
    e2e_fixtures(db)
    names = db.scalars(select(Company.name)).all()
    assert names and all("(test data)" in n for n in names)
    jobs = db.scalars(select(Job)).all()
    assert len(jobs) >= 8
    assert all(
        j.application_url.startswith("https://example.com/") for j in jobs if j.application_url
    )
    e2e_fixtures(db)  # idempotent
    assert db.scalar(select(func.count()).select_from(Job)) == len(jobs)


def test_e2e_fixtures_create_admin_and_disabled_source(db):
    from app.models import JobSource, User

    e2e_fixtures(db)
    admin = db.scalar(select(User).where(User.email == "admin@example.com"))
    assert admin is not None and {"admin", "super_admin"} <= admin.role_names
    source = db.scalar(select(JobSource).where(JobSource.identifier == "fixture-board"))
    assert source is not None and source.enabled is False and "(test data)" in source.company_name


def test_e2e_run_alerts_refuses_outside_test_env(db, monkeypatch):
    import pytest

    from app.cli import e2e_run_alerts

    monkeypatch.setattr(get_settings(), "ENV", "development")
    with pytest.raises(SystemExit):
        e2e_run_alerts(db, transport=lambda mail: None)


def test_e2e_run_alerts_publishes_a_labelled_job_and_sends_the_alert(db):
    from datetime import UTC, datetime, timedelta

    from app.cli import e2e_run_alerts
    from app.models import JobAlert, Role, User, UserRole

    user = User(
        email="alerts@example.com",
        password_hash="x",
        full_name="Al Ert",
        email_verified_at=datetime.now(UTC) - timedelta(days=1),
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role=Role.candidate))
    db.add(
        JobAlert(
            user_id=user.id,
            name="Fixture",
            query={"q": "fixture alert"},
            frequency="instant",
            created_at=datetime.now(UTC) - timedelta(minutes=5),
        )
    )
    db.flush()
    sent = []
    result = e2e_run_alerts(db, transport=sent.append)
    assert result == {"queued": 1, "sent": 1}
    assert sent[0].to == "alerts@example.com"
    assert "(test data)" in sent[0].text and "List-Unsubscribe" in sent[0].headers
    from sqlalchemy import select

    from app.models import Job

    statuses = db.scalars(select(Job.status).where(Job.slug.like("fixture-alert-job-%"))).all()
    assert [str(x) for x in statuses] == [
        "closed"
    ]  # closed after use: other tests' counts stay put


def test_e2e_fixtures_give_an_existing_admin_the_test_authenticator(db):
    """An e2e database from before Phase 4 already has the admin, without an authenticator."""
    from app.cli import E2E_ADMIN_PASSWORD, E2E_ADMIN_TOTP, create_admin
    from app.core.mfa import decrypt_secret
    from app.models import User

    create_admin(db, email="admin@example.com", full_name="E2E Admin", password=E2E_ADMIN_PASSWORD)
    db.flush()
    e2e_fixtures(db)
    admin = db.scalar(select(User).where(User.email == "admin@example.com"))
    assert admin.mfa_enabled_at is not None and decrypt_secret(admin.mfa_secret) == E2E_ADMIN_TOTP
