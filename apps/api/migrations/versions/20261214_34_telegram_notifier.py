"""Add Telegram notifier link fields.

Revision ID: 20261214_34
Revises: 20261212_33
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_34"
down_revision: str | None = "20261212_33"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("telegram_chat_id", sa.String(length=64)))
    op.add_column(
        "users", sa.Column("telegram_link_token_hash", sa.String(length=64))
    )
    op.add_column(
        "users", sa.Column("telegram_link_expires_at", sa.DateTime(timezone=True))
    )
    op.create_index(
        "uq_users_telegram_chat_id",
        "users",
        ["telegram_chat_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_users_telegram_chat_id", table_name="users")
    op.drop_column("users", "telegram_link_expires_at")
    op.drop_column("users", "telegram_link_token_hash")
    op.drop_column("users", "telegram_chat_id")
