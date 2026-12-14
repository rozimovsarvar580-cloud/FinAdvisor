"""Add weekly digest preferences.

Revision ID: 20261212_33
Revises: 20261210_32
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261212_33"
down_revision: str | None = "20261210_32"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "weekly_digest_opt_in",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("weekly_digest_last_sent_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_users_weekly_digest_opt_in", "users", ["weekly_digest_opt_in"]
    )


def downgrade() -> None:
    op.drop_index("ix_users_weekly_digest_opt_in", table_name="users")
    op.drop_column("users", "weekly_digest_last_sent_at")
    op.drop_column("users", "weekly_digest_opt_in")
