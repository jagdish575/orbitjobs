"""Database URLs as hosting providers give them (Neon: postgresql://…, pooled through PgBouncer)."""

from app.core.db import engine_options, normalise_url


def test_plain_postgres_urls_use_psycopg():
    assert (
        normalise_url("postgres://u:p@h/db?sslmode=require")
        == "postgresql+psycopg://u:p@h/db?sslmode=require"
    )
    assert normalise_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalise_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"


def test_pooled_neon_host_disables_prepared_statements():
    pooled = engine_options(
        "postgresql+psycopg://u:p@ep-x-pooler.us-east-2.aws.neon.tech/db?sslmode=require"
    )
    assert pooled["connect_args"]["prepare_threshold"] is None
    assert pooled["pool_pre_ping"] is True and pooled["pool_recycle"] <= 300
    direct = engine_options("postgresql+psycopg://u:p@ep-x.us-east-2.aws.neon.tech/db")
    assert "prepare_threshold" not in direct.get("connect_args", {})


def test_celery_uses_tls_for_rediss_urls():
    import ssl

    from workers.celery_app import tls_options

    assert tls_options("redis://localhost:6379/0") == {}
    opts = tls_options("rediss://default:x@eu1.upstash.io:6379")
    assert opts["broker_use_ssl"]["ssl_cert_reqs"] == ssl.CERT_REQUIRED
    assert opts["redis_backend_use_ssl"]["ssl_cert_reqs"] == ssl.CERT_REQUIRED
