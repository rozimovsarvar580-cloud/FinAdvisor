"""Add anonymous customer surveys and responses.

Revision ID: 20261210_30
Revises: 20261210_29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_30"
down_revision: str | None = "20261210_29"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "customer_surveys",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("public_id", sa.String(length=64), nullable=False),
        sa.Column("locale", sa.String(length=5), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id", name="uq_customer_surveys_public_id"),
    )
    op.create_index("ix_customer_surveys_owner_id", "customer_surveys", ["owner_id"])
    op.create_index(
        "ix_customer_surveys_owner_created",
        "customer_surveys",
        ["owner_id", "created_at"],
    )
    op.create_table(
        "customer_survey_responses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "survey_id",
            sa.String(length=36),
            sa.ForeignKey("customer_surveys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_customer_survey_responses_survey_id",
        "customer_survey_responses",
        ["survey_id"],
    )
    op.create_index(
        "ix_customer_survey_responses_survey_submitted",
        "customer_survey_responses",
        ["survey_id", "submitted_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_customer_survey_responses_survey_submitted",
        table_name="customer_survey_responses",
    )
    op.drop_index(
        "ix_customer_survey_responses_survey_id",
        table_name="customer_survey_responses",
    )
    op.drop_table("customer_survey_responses")
    op.drop_index("ix_customer_surveys_owner_created", table_name="customer_surveys")
    op.drop_index("ix_customer_surveys_owner_id", table_name="customer_surveys")
    op.drop_table("customer_surveys")
