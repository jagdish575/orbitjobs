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
