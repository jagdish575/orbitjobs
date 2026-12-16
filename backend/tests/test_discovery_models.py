import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import AgentConfiguration, JobSource, JobSourceRecord


def test_agent_configuration_seeded_with_defaults(db):
    config = db.scalar(select(AgentConfiguration).where(AgentConfiguration.id == 1))
    assert config is not None
    assert config.daily_target == 50
    assert config.state == "running"


def test_source_new_sources_are_disabled(db):
    source = JobSource(kind="greenhouse", identifier="acme", company_name="Acme")
    db.add(source)
    db.flush()
    assert source.enabled is False


def test_record_unique_per_source_and_external_id(db):
    source = JobSource(kind="lever", identifier="acme", company_name="Acme")
    db.add(source)
    db.flush()
    db.add(JobSourceRecord(source_id=source.id, external_id="1", raw={}, raw_hash="h"))
    db.flush()
    db.add(JobSourceRecord(source_id=source.id, external_id="1", raw={}, raw_hash="h"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_source_unique_per_kind_and_identifier(db):
    db.add(JobSource(kind="ashby", identifier="acme", company_name="Acme"))
    db.flush()
    db.add(JobSource(kind="ashby", identifier="acme", company_name="Acme 2"))
    with pytest.raises(IntegrityError):
        db.flush()
