"""Persist owner-scoped research results for caching.

Revision ID: 20261210_28
Revises: 20261027_27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_28"
down_revision: str | None = "20261027_27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_cache_entries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("operation", sa.String(length=16), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("query", sa.String(length=2048), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "operation",
            "cache_key",
            name="uq_research_cache_owner_operation_key",
        ),
    )
    op.create_index(
        "ix_research_cache_entries_owner_id",
        "research_cache_entries",
        ["owner_id"],
    )
    op.create_index(
        "ix_research_cache_expires_at",
        "research_cache_entries",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_research_cache_expires_at", table_name="research_cache_entries")
    op.drop_index("ix_research_cache_entries_owner_id", table_name="research_cache_entries")
    op.drop_table("research_cache_entries")
