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
