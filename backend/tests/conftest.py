import os

os.environ.setdefault("ENV", "test")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://joborbit:joborbit_dev@localhost:5434/joborbit_test"
)
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:6381/15")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production-use-0123456789")
os.environ.setdefault("FRONTEND_ORIGIN", "http://localhost:3000")
# Tests must never call the real AI provider, whatever .env contains.
os.environ["EURI_API_KEY"] = ""
import tempfile  # noqa: E402

os.environ["MEDIA_ROOT"] = tempfile.mkdtemp(prefix="joborbit-media-")
os.environ["RESUME_ROOT"] = tempfile.mkdtemp(prefix="joborbit-resumes-")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
import redis as redis_lib  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.db import engine, get_db  # noqa: E402
from app.core.redis import get_redis  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _migrated_schema() -> None:
    from pathlib import Path

    from alembic.config import Config

    from alembic import command

    backend = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "alembic"))
    cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(cfg, "head")


@pytest.fixture
def redis_client() -> Iterator[redis_lib.Redis]:
    client = redis_lib.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    client.flushdb()
    yield client
    client.flushdb()


@pytest.fixture
def db() -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def outbox():
    from app.core.email import FakeEmailSender

    return FakeEmailSender()


@pytest.fixture
def app(db: Session, redis_client: redis_lib.Redis, outbox):
    from app.core.email import get_email_sender

    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    application.dependency_overrides[get_redis] = lambda: redis_client
    application.dependency_overrides[get_email_sender] = lambda: outbox
    return application


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app, base_url="http://testserver") as c:
        yield c
