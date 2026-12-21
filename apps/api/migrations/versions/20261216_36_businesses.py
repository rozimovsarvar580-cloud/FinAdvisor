"""Add owner-scoped businesses and attach existing records.

Revision ID: 20261216_36
Revises: 20261215_35
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_36"
down_revision: str | None = "20261215_35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


RESOURCE_TABLES = (
    "saved_business_plans",
    "chat_conversations",
    "ledger_entries",
    "accounting_records",
)


def upgrade() -> None:
    op.create_table(
        "businesses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "owner_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("sector_id", sa.String(length=64), nullable=False),
        sa.Column("stage", sa.String(length=16), server_default="idea", nullable=False),
        sa.Column("short_description", sa.String(length=2000), nullable=True),
        sa.Column("location", sa.String(length=300), server_default="", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="UZS", nullable=False),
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
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("stage IN ('idea', 'running')", name="ck_businesses_stage"),
        sa.CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_businesses_currency",
        ),
    )
    op.create_index("ix_businesses_owner_id", "businesses", ["owner_id"])
    op.create_index(
        "ix_businesses_owner_archived", "businesses", ["owner_id", "archived_at"]
    )

    for table_name in RESOURCE_TABLES:
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.add_column(sa.Column("business_id", sa.String(length=36)))
            batch_op.create_foreign_key(
                f"fk_{table_name}_business_id_businesses",
                "businesses",
                ["business_id"],
                ["id"],
                ondelete="SET NULL",
            )
            batch_op.create_index(
                f"ix_{table_name}_business_id", ["business_id"]
            )

    connection = op.get_bind()
    user_table = sa.table(
        "users",
        sa.column("id", sa.String(length=36)),
        sa.column("name", sa.String(length=200)),
    )
    plan_table = sa.table(
        "saved_business_plans",
        sa.column("id", sa.String(length=64)),
        sa.column("owner_id", sa.String(length=36)),
        sa.column("business_name", sa.String(length=200)),
        sa.column("location", sa.String(length=300)),
        sa.column("sector_id", sa.String(length=64)),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    owner_columns = [
        sa.select(sa.column("owner_id", sa.String(length=36))).select_from(
            sa.table(table_name, sa.column("owner_id", sa.String(length=36)))
        )
        for table_name in RESOURCE_TABLES
    ]
    owner_ids = connection.execute(sa.union(*owner_columns)).scalars().all()
    businesses = sa.table(
        "businesses",
        sa.column("id", sa.String(length=36)),
        sa.column("owner_id", sa.String(length=36)),
        sa.column("name", sa.String(length=200)),
        sa.column("sector_id", sa.String(length=64)),
        sa.column("stage", sa.String(length=16)),
        sa.column("location", sa.String(length=300)),
        sa.column("currency", sa.String(length=3)),
    )

    for owner_id in owner_ids:
        user_name = connection.scalar(
            sa.select(user_table.c.name).where(user_table.c.id == owner_id)
        )
        plan = connection.execute(
            sa.select(
                plan_table.c.business_name,
                plan_table.c.location,
                plan_table.c.sector_id,
            )
            .where(plan_table.c.owner_id == owner_id)
            .order_by(plan_table.c.created_at, plan_table.c.id)
            .limit(1)
        ).first()
        business_id = str(uuid.uuid4())
        connection.execute(
            businesses.insert().values(
                id=business_id,
                owner_id=owner_id,
                name=(plan.business_name if plan else None) or user_name or "Business",
                sector_id=(plan.sector_id if plan else None) or "generic_other",
                stage="idea",
                location=(plan.location if plan else None) or "",
                currency="UZS",
            )
        )
        for table_name in RESOURCE_TABLES:
            resource_table = sa.table(
                table_name,
                sa.column("owner_id", sa.String(length=36)),
                sa.column("business_id", sa.String(length=36)),
            )
            connection.execute(
                resource_table.update()
                .where(resource_table.c.owner_id == owner_id)
                .values(business_id=business_id)
            )


def downgrade() -> None:
    for table_name in reversed(RESOURCE_TABLES):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.drop_index(f"ix_{table_name}_business_id")
            batch_op.drop_constraint(
                f"fk_{table_name}_business_id_businesses", type_="foreignkey"
            )
            batch_op.drop_column("business_id")
    op.drop_index("ix_businesses_owner_archived", table_name="businesses")
    op.drop_index("ix_businesses_owner_id", table_name="businesses")
    op.drop_table("businesses")
