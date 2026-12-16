import os
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command

BACKEND = Path(__file__).resolve().parents[1]
SCRATCH_URL = os.environ["DATABASE_URL"].rsplit("/", 1)[0] + "/joborbit_migrate"


def _config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_upgrade_then_downgrade_roundtrip():
    cfg = _config(SCRATCH_URL)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    tables = set(inspect(create_engine(SCRATCH_URL)).get_table_names())
    expected = {
        "users",
        "user_roles",
        "user_sessions",
        "auth_tokens",
        "candidate_profiles",
        "skills",
        "candidate_skills",
        "companies",
        "employer_profiles",
        "job_categories",
        "jobs",
        "job_skills",
        "outbound_clicks",
        "newsletter_subscribers",
        "contact_messages",
        "audit_logs",
        "job_sources",
        "job_source_records",
        "job_duplicates",
        "job_processing_logs",
        "job_verification_logs",
        "agent_configurations",
        "agent_runs",
        "agent_logs",
        "ai_usage",
    }
    assert expected <= tables
    command.downgrade(cfg, "base")
