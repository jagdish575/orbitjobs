"""seed job category taxonomy

Revision ID: 0002
Revises: 0001
"""
import uuid

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CATEGORIES = [
    "software-development", "ai-machine-learning", "data-science", "it-infrastructure",
    "cybersecurity", "product-management", "design", "finance", "banking", "accounting",
    "marketing", "sales", "customer-support", "healthcare", "education", "engineering",
    "manufacturing", "hospitality", "retail", "logistics", "human-resources", "legal",
    "operations", "government", "other",
]


def upgrade() -> None:
    table = sa.table("job_categories", sa.column("id", sa.Uuid), sa.column("slug", sa.String),
                     sa.column("name_key", sa.String))
    op.bulk_insert(table, [{"id": uuid.uuid4(), "slug": s, "name_key": f"categories.{s}"}
                           for s in CATEGORIES])


def downgrade() -> None:
    op.execute("DELETE FROM job_categories")
