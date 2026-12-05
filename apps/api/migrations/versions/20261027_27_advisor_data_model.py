"""Create advisor report and session tables.

Revision ID: 20261027_27
Revises: 20261027_26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261027_27"
down_revision: str | None = "20261027_26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "advisor_reports",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            sa.String(length=64),
            sa.ForeignKey("saved_business_plans.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("input", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("output", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("sources", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column(
            "assumptions",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_advisor_reports_user_id",
        "advisor_reports",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_reports_plan_id",
        "advisor_reports",
        ["plan_id"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_reports_type",
        "advisor_reports",
        ["type"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_reports_created_at",
        "advisor_reports",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_reports_user_created",
        "advisor_reports",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_reports_user_plan",
        "advisor_reports",
        ["user_id", "plan_id"],
        unique=False,
    )

    op.create_table(
        "advisor_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            sa.String(length=64),
            sa.ForeignKey("saved_business_plans.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "title",
            sa.String(length=200),
            server_default="Advisor",
            nullable=False,
        ),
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
    )
    op.create_index(
        "ix_advisor_sessions_user_id",
        "advisor_sessions",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_sessions_plan_id",
        "advisor_sessions",
        ["plan_id"],
        unique=False,
    )
    op.create_index(
        "ix_advisor_sessions_user_updated",
        "advisor_sessions",
        ["user_id", "updated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_advisor_sessions_user_updated", table_name="advisor_sessions")
    op.drop_index("ix_advisor_sessions_plan_id", table_name="advisor_sessions")
    op.drop_index("ix_advisor_sessions_user_id", table_name="advisor_sessions")
    op.drop_table("advisor_sessions")
    op.drop_index("ix_advisor_reports_user_plan", table_name="advisor_reports")
    op.drop_index("ix_advisor_reports_user_created", table_name="advisor_reports")
    op.drop_index("ix_advisor_reports_created_at", table_name="advisor_reports")
    op.drop_index("ix_advisor_reports_type", table_name="advisor_reports")
    op.drop_index("ix_advisor_reports_plan_id", table_name="advisor_reports")
    op.drop_index("ix_advisor_reports_user_id", table_name="advisor_reports")
    op.drop_table("advisor_reports")
