"""Add owner-scoped competitor records.

Revision ID: 20261210_29
Revises: 20261210_28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_29"
down_revision: str | None = "20261210_28"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "competitors",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("location", sa.String(length=300), nullable=False),
        sa.Column("offer", sa.String(length=500), nullable=False),
        sa.Column("price_points", sa.JSON(), nullable=False),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("weaknesses", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("source_refs", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_competitors_owner_id",
        "competitors",
        ["owner_id"],
    )
    op.create_index(
        "ix_competitors_owner_created",
        "competitors",
        ["owner_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_competitors_owner_created", table_name="competitors")
    op.drop_index("ix_competitors_owner_id", table_name="competitors")
    op.drop_table("competitors")
