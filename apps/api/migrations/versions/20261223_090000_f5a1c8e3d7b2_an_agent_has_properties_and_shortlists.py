"""an_agent_has_properties_and_shortlists

Revision ID: f5a1c8e3d7b2
Revises: e4f7b2d8a6c9
Create Date: 2026-12-23 09:00:00.000000

"""

from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f5a1c8e3d7b2"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "e4f7b2d8a6c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ID = sa.String(length=36)
MOMENT = sa.DateTime(timezone=True)


def _create(table: str, owners: dict[str, str], *columns: sa.Column[Any]) -> bool:
    """Create the table and an index per owner, unless the database has it already."""
    if sa.inspect(op.get_bind()).has_table(table):
        return False
    op.create_table(
        table,
        sa.Column("id", ID, nullable=False),
        *(sa.Column(column, ID, nullable=False) for column in owners),
        *columns,
        *(
            sa.ForeignKeyConstraint(
                [column],
                [f"{target}.id"],
                name=op.f(f"fk_{table}_{column}_{target}"),
                ondelete="CASCADE",
            )
            for column, target in owners.items()
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    )
    for column in owners:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=False)
    return True


def upgrade() -> None:
    """Upgrade database schema."""
    if _create(
        "agent_properties",
        {"user_id": "users"},
        sa.Column("reference", sa.String(length=100), nullable=True),
        sa.Column("source_key", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("address", sa.String(length=300), nullable=True),
        sa.Column("property_type", sa.String(length=20), nullable=False),
        sa.Column("listing_type", sa.String(length=20), nullable=False),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("area_sqm", sa.Float(), nullable=True),
        sa.Column("rooms", sa.Float(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", MOMENT, nullable=False),
        sa.Column("updated_at", MOMENT, nullable=False),
    ):
        op.create_index(
            "uq_agent_properties_source",
            "agent_properties",
            ["user_id", "source_key"],
            unique=True,
        )

    if _create(
        "shortlists",
        {"user_id": "users"},
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("share_token", sa.String(length=64), nullable=True),
        sa.Column("created_at", MOMENT, nullable=False),
        sa.Column("updated_at", MOMENT, nullable=False),
    ):
        op.create_index(
            op.f("ix_shortlists_share_token"), "shortlists", ["share_token"], unique=True
        )

    if _create(
        "shortlist_items",
        {"user_id": "users", "shortlist_id": "shortlists", "property_id": "agent_properties"},
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("reaction", sa.String(length=20), nullable=True),
        sa.Column("reacted_at", MOMENT, nullable=True),
        sa.Column("created_at", MOMENT, nullable=False),
    ):
        op.create_index(
            "uq_shortlist_items_property",
            "shortlist_items",
            ["shortlist_id", "property_id"],
            unique=True,
        )


def downgrade() -> None:
    """Downgrade database schema."""
    for table in ("shortlist_items", "shortlists", "agent_properties"):
        op.drop_table(table)
