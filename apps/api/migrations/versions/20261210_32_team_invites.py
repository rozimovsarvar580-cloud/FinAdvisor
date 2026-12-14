"""Add team invitations and accountant memberships.

Revision ID: 20261210_32
Revises: 20261210_31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_32"
down_revision: str | None = "20261210_31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "team_invitations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "accepted_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'revoked', 'expired')",
            name="ck_team_invitations_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_team_invitations_token_hash"),
    )
    op.create_index("ix_team_invitations_owner_id", "team_invitations", ["owner_id"])
    op.create_index(
        "ix_team_invitations_owner_status",
        "team_invitations",
        ["owner_id", "status"],
    )
    op.create_table(
        "team_memberships",
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "accountant_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "owner_id != accountant_user_id",
            name="ck_team_memberships_distinct_users",
        ),
        sa.PrimaryKeyConstraint("owner_id", "accountant_user_id"),
        sa.UniqueConstraint(
            "accountant_user_id", name="uq_team_memberships_accountant"
        ),
    )
    op.create_index("ix_team_memberships_owner_id", "team_memberships", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_team_memberships_owner_id", table_name="team_memberships")
    op.drop_table("team_memberships")
    op.drop_index("ix_team_invitations_owner_status", table_name="team_invitations")
    op.drop_index("ix_team_invitations_owner_id", table_name="team_invitations")
    op.drop_table("team_invitations")
