import json
from pathlib import Path

from sqlalchemy import func, select

from app.cli import seed_sources
from app.models import JobSource
from app.schemas.admin import IDENTIFIER

FILE = Path(__file__).resolve().parents[1] / "app" / "data" / "starter_sources.json"


def entries():
    return json.loads(FILE.read_text())["sources"]


def test_file_is_valid():
    import re

    data = entries()
    assert len(data) >= 60
    keys = [(e["kind"], e["identifier"]) for e in data]
    assert len(keys) == len(set(keys))
    for e in data:
        assert e["kind"] in {"greenhouse", "lever", "ashby"}
        assert re.match(IDENTIFIER, e["identifier"])
        assert e["company_name"].strip() == e["company_name"] and e["company_name"]
        assert e["terms_url"].startswith("https://")


def test_seed_inserts_disabled_and_is_idempotent(db):
    assert seed_sources(db) == len(entries())
    assert seed_sources(db) == 0
    total = db.scalar(select(func.count()).select_from(JobSource))
    enabled = db.scalar(
        select(func.count()).select_from(JobSource).where(JobSource.enabled.is_(True))
    )
    assert total == len(entries()) and enabled == 0
