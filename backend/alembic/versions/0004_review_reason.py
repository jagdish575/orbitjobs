"""jobs.review_reason: why a job waits in needs_review

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("review_reason", sa.String(20), nullable=True))
    # Jobs already waiting: a dedup log entry means a possible duplicate; otherwise a link problem.
    op.execute(
        """
        UPDATE jobs SET review_reason = CASE
          WHEN EXISTS (SELECT 1 FROM job_processing_logs l
                       WHERE l.job_id = jobs.id AND l.step = 'dedup') THEN 'duplicate'
          ELSE 'verify_errors' END
        WHERE status = 'needs_review'
        """
    )


def downgrade() -> None:
    op.drop_column("jobs", "review_reason")
