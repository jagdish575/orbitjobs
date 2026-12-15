import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models import Company, Job, User


def test_email_unique_case_insensitive(db):
    db.add(User(email="A@x.io", password_hash="h", full_name="A"))
    db.flush()
    db.add(User(email="a@x.io", password_hash="h", full_name="B"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_job_search_vector_is_generated(db):
    company = Company(name="Acme", slug="acme")
    db.add(company)
    db.flush()
    db.add(
        Job(
            slug="python-dev",
            title="Python Developer",
            company_id=company.id,
            description="Build APIs",
            location_text="Berlin",
            status="active",
        )
    )
    db.flush()
    hit = db.execute(
        select(Job.slug).where(
            Job.search_vector.op("@@")(text("websearch_to_tsquery('simple','python')"))
        )
    ).scalar_one()
    assert hit == "python-dev"
