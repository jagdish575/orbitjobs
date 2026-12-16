"""Phase 3: resumes, saved and viewed jobs, applications, alerts, email engine.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import CITEXT, JSONB, UUID

from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _ts(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=None if nullable else sa.func.now(),
        nullable=nullable,
    )


def _user(primary_key: bool = False, ondelete: str = "CASCADE", nullable: bool = False):
    return sa.Column(
        "user_id",
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete=ondelete),
        primary_key=primary_key,
        nullable=nullable,
    )


def _job(primary_key: bool = False):
    return sa.Column(
        "job_id",
        UUID(as_uuid=True),
        sa.ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=primary_key,
        nullable=False,
    )


def upgrade() -> None:
    op.add_column(
        "jobs", sa.Column("skills_version", sa.Integer, server_default="0", nullable=False)
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("projects", JSONB, server_default="[]", nullable=False),
    )
    op.add_column(
        "agent_configurations",
        sa.Column("ai_resume_daily_tokens", sa.Integer, server_default="2000", nullable=False),
    )

    op.create_table(
        "resumes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _user(),
        sa.Column("file_key", sa.String(100), nullable=False, unique=True),
        sa.Column("original_name", sa.String(200), nullable=False),
        sa.Column("mime", sa.String(80), nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("scan_status", sa.String(10), nullable=False),
        sa.Column("is_primary", sa.Boolean, nullable=False, server_default="false"),
        _ts("created_at"),
        sa.CheckConstraint("scan_status IN ('clean', 'skipped')", name="ck_resume_scan"),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_table(
        "resume_extractions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "resume_id",
            UUID(as_uuid=True),
            sa.ForeignKey("resumes.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("fields", JSONB, nullable=False, server_default="{}"),
        sa.Column("sources", JSONB, nullable=False, server_default="{}"),
        sa.Column("raw_text", sa.Text),
        sa.Column("ai_used", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("ai_unavailable", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        _ts("created_at"),
        _ts("wiped_at", nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'applied', 'discarded')", name="ck_extraction_status"
        ),
    )
    op.create_table(
        "saved_jobs", _user(primary_key=True), _job(primary_key=True), _ts("created_at")
    )
    op.create_table("job_views", _user(primary_key=True), _job(primary_key=True), _ts("viewed_at"))
    op.create_table(
        "job_applications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _user(),
        _job(),
        sa.Column("status", sa.String(15), nullable=False),
        sa.Column("notes", sa.String(2000)),
        _ts("applied_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("user_id", "job_id", name="uq_application_user_job"),
        sa.CheckConstraint(
            "status IN ('applied', 'interviewing', 'offer', 'rejected', 'withdrawn')",
            name="ck_application_status",
        ),
    )
    op.create_index("ix_job_applications_user_id", "job_applications", ["user_id"])
    op.create_table(
        "job_alerts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _user(),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("query", JSONB, nullable=False, server_default="{}"),
        sa.Column("frequency", sa.String(10), nullable=False),
        sa.Column("min_match", sa.Integer),
        _ts("last_run_at", nullable=True),
        _ts("created_at"),
        sa.CheckConstraint(
            "frequency IN ('instant', 'daily', 'weekly', 'off')", name="ck_alert_frequency"
        ),
    )
    op.create_index("ix_job_alerts_user_id", "job_alerts", ["user_id"])
    op.create_table(
        "notification_preferences",
        _user(primary_key=True),
        sa.Column("digest", sa.String(10), nullable=False, server_default="off"),
        sa.Column("reminders", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("alert_default", sa.String(10), nullable=False, server_default="daily"),
        sa.Column("reminders_sent", sa.Integer, nullable=False, server_default="0"),
        _ts("last_reminder_at", nullable=True),
        sa.CheckConstraint("digest IN ('off', 'daily', 'weekly')", name="ck_pref_digest"),
        sa.CheckConstraint(
            "alert_default IN ('instant', 'daily', 'weekly')", name="ck_pref_alert_default"
        ),
    )
    op.create_table(
        "email_notifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _user(ondelete="SET NULL", nullable=True),
        sa.Column("email", CITEXT, nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("locale", sa.String(10), nullable=False),
        sa.Column("context", JSONB, nullable=False, server_default="{}"),
        sa.Column("dedupe_key", sa.String(200), nullable=False, unique=True),
        sa.Column("transactional", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("status", sa.String(12), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(300)),
        _ts("scheduled_for"),
        _ts("sent_at", nullable=True),
        _ts("created_at"),
        sa.CheckConstraint(
            "status IN ('queued', 'sent', 'failed', 'suppressed', 'skipped')",
            name="ck_email_status",
        ),
    )
    op.create_index("ix_email_notifications_user_id", "email_notifications", ["user_id"])
    op.create_index("ix_email_notifications_status", "email_notifications", ["status"])
    op.create_table(
        "email_delivery_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "notification_id",
            UUID(as_uuid=True),
            sa.ForeignKey("email_notifications.id", ondelete="CASCADE"),
        ),
        sa.Column("smtp_code", sa.Integer),
        sa.Column("message", sa.String(300)),
        sa.Column("latency_ms", sa.Integer, nullable=False, server_default="0"),
        _ts("created_at"),
    )
    op.create_index(
        "ix_email_delivery_logs_notification_id", "email_delivery_logs", ["notification_id"]
    )
    op.create_table(
        "email_suppressions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", CITEXT, nullable=False, unique=True),
        sa.Column("reason", sa.String(300), nullable=False),
        _ts("created_at"),
    )
    op.create_table(
        "notification_jobs",
        _user(primary_key=True),
        _job(primary_key=True),
        sa.Column(
            "notification_id",
            UUID(as_uuid=True),
            sa.ForeignKey("email_notifications.id", ondelete="SET NULL"),
        ),
        _ts("created_at"),
    )


def downgrade() -> None:
    for table in (
        "notification_jobs",
        "email_suppressions",
        "email_delivery_logs",
        "email_notifications",
        "notification_preferences",
        "job_alerts",
        "job_applications",
        "job_views",
        "saved_jobs",
        "resume_extractions",
        "resumes",
    ):
        op.drop_table(table)
    op.drop_column("agent_configurations", "ai_resume_daily_tokens")
    op.drop_column("candidate_profiles", "projects")
    op.drop_column("jobs", "skills_version")
