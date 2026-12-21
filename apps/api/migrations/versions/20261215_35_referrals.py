"""Add referral codes and reward ledger.

Revision ID: 20261215_35
Revises: 20261214_34
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261215_35"
down_revision: str | None = "20261214_34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("referral_code", sa.String(length=12)))
    users = sa.table(
        "users",
        sa.column("id", sa.String()),
        sa.column("referral_code", sa.String(length=12)),
    )
    connection = op.get_bind()
    for (user_id,) in connection.execute(sa.select(users.c.id)):
        connection.execute(
            users.update()
            .where(users.c.id == user_id)
            .values(referral_code=uuid.uuid4().hex[:12].upper())
        )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "referral_code", existing_type=sa.String(length=12), nullable=False
        )
    op.create_index(
        "uq_users_referral_code", "users", ["referral_code"], unique=True
    )

    op.create_table(
        "referrals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "referrer_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "referred_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("referral_code", sa.String(length=12), nullable=False),
        sa.Column(
            "first_paid_invoice_id",
            sa.String(length=36),
            sa.ForeignKey("invoices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("rewarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "referrer_user_id != referred_user_id",
            name="ck_referrals_distinct_users",
        ),
        sa.UniqueConstraint("referred_user_id", name="uq_referrals_referred_user"),
        sa.UniqueConstraint(
            "first_paid_invoice_id", name="uq_referrals_first_paid_invoice"
        ),
    )
    op.create_index(
        "ix_referrals_referrer_created",
        "referrals",
        ["referrer_user_id", "created_at"],
    )

    op.create_table(
        "referral_rewards",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "referral_id",
            sa.String(length=36),
            sa.ForeignKey("referrals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "beneficiary_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column(
            "applied_subscription_id",
            sa.String(length=36),
            sa.ForeignKey("subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("days > 0", name="ck_referral_rewards_days_positive"),
        sa.CheckConstraint(
            "status IN ('pending', 'applied')",
            name="ck_referral_rewards_status",
        ),
        sa.UniqueConstraint(
            "referral_id",
            "beneficiary_user_id",
            name="uq_referral_rewards_referral_beneficiary",
        ),
    )
    op.create_index(
        "ix_referral_rewards_beneficiary_status",
        "referral_rewards",
        ["beneficiary_user_id", "status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_referral_rewards_beneficiary_status", table_name="referral_rewards"
    )
    op.drop_table("referral_rewards")
    op.drop_index("ix_referrals_referrer_created", table_name="referrals")
    op.drop_table("referrals")
    op.drop_index("uq_users_referral_code", table_name="users")
    op.drop_column("users", "referral_code")
