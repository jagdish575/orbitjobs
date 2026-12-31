from collections.abc import Iterator
from urllib.parse import urlsplit

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


def normalise_url(url: str) -> str:
    return Settings._psycopg_driver(url)


def engine_options(url: str) -> dict:
    """Pooled hosts (Neon's "-pooler" PgBouncer in transaction mode) can't keep server-side
    prepared statements between transactions, so psycopg must not prepare them. Serverless
    instances also lose idle connections, hence pre-ping and a short recycle."""
    options: dict = {"pool_pre_ping": True, "pool_recycle": 300, "pool_size": 5, "max_overflow": 5}
    host = urlsplit(url).hostname or ""
    if "-pooler" in host:
        options["connect_args"] = {"prepare_threshold": None}
    return options


_url = get_settings().DATABASE_URL
engine = create_engine(_url, **engine_options(_url))
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
