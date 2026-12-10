"""Store owner-scoped feedback originals and sanitized items separately.

Revision ID: 20261210_31
Revises: 20261210_30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_31"
down_revision: str | None = "20261210_30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_imports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_format", sa.String(length=8), nullable=False),
        sa.Column("original_content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedback_imports_owner_id", "feedback_imports", ["owner_id"])
    op.create_index(
        "ix_feedback_imports_owner_created",
        "feedback_imports",
        ["owner_id", "created_at"],
    )
    op.create_table(
        "feedback_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "import_id",
            sa.String(length=36),
            sa.ForeignKey("feedback_imports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sanitized_text", sa.Text(), nullable=False),
        sa.Column("redacted_types", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedback_items_import_id", "feedback_items", ["import_id"])
    op.create_index("ix_feedback_items_owner_id", "feedback_items", ["owner_id"])
    op.create_index(
        "ix_feedback_items_import_created",
        "feedback_items",
        ["import_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_feedback_items_import_created", table_name="feedback_items")
    op.drop_index("ix_feedback_items_owner_id", table_name="feedback_items")
    op.drop_index("ix_feedback_items_import_id", table_name="feedback_items")
    op.drop_table("feedback_items")
    op.drop_index("ix_feedback_imports_owner_created", table_name="feedback_imports")
    op.drop_index("ix_feedback_imports_owner_id", table_name="feedback_imports")
    op.drop_table("feedback_imports")
