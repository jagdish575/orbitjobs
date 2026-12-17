"""Phase 4: employer jobs, recruiter invites, job page views, admin MFA.

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import CITEXT, UUID

from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_STATUSES = (
    "pending_verification",
    "verified",
    "active",
    "expired",
    "closed",
    "rejected",
    "needs_review",
)


def upgrade() -> None:
    # New enum values must be committed before anything can use them.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE job_status ADD VALUE IF NOT EXISTS 'draft'")
        op.execute("ALTER TYPE job_status ADD VALUE IF NOT EXISTS 'deleted'")
    op.alter_column("jobs", "review_reason", type_=sa.String(30))
    op.add_column(
        "jobs", sa.Column("origin", sa.String(12), server_default="discovery", nullable=False)
    )
    op.add_column(
        "jobs",
        sa.Column("created_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    op.add_column("jobs", sa.Column("expires_at", sa.DateTime(timezone=True)))
    op.add_column("jobs", sa.Column("status_before_delete", sa.String(30)))
    op.add_column(
        "employer_profiles",
        sa.Column("is_owner", sa.Boolean, server_default="false", nullable=False),
    )
    op.execute(
        "UPDATE employer_profiles SET is_owner = true"
    )  # existing creators own their company
    op.add_column("users", sa.Column("mfa_enabled_at", sa.DateTime(timezone=True)))
    op.create_table(
        "recruiter_invites",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "company_id",
            UUID(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", CITEXT, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("invited_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_recruiter_invites_company_id", "recruiter_invites", ["company_id"])
    op.create_table(
        "job_page_views",
        sa.Column(
            "job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("views", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("job_page_views")
    op.drop_table("recruiter_invites")
    op.drop_column("users", "mfa_enabled_at")
    op.drop_column("employer_profiles", "is_owner")
    op.drop_column("jobs", "status_before_delete")
    op.drop_column("jobs", "expires_at")
    op.drop_column("jobs", "created_by")
    op.drop_column("jobs", "origin")
    # Postgres cannot drop enum values: rebuild the type without draft and deleted.
    op.execute("UPDATE jobs SET status = 'rejected' WHERE status::text IN ('draft', 'deleted')")
    op.execute("ALTER TYPE job_status RENAME TO job_status_old")
    op.execute("CREATE TYPE job_status AS ENUM (" + ", ".join(f"'{s}'" for s in OLD_STATUSES) + ")")
    op.execute("ALTER TABLE jobs ALTER COLUMN status DROP DEFAULT")
    op.execute(
        "ALTER TABLE jobs ALTER COLUMN status TYPE job_status USING status::text::job_status"
    )
    op.execute("DROP TYPE job_status_old")
    op.alter_column("jobs", "review_reason", type_=sa.String(20))
