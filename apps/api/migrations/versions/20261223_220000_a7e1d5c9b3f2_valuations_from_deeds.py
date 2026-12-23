"""valuations_from_deeds

Revision ID: a7e1d5c9b3f2
Revises: f9c4d2b8e6a1
Create Date: 2026-12-23 22:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7e1d5c9b3f2"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "f9c4d2b8e6a1"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ID = sa.String(length=36)


def _of_an_account(table: str) -> sa.ForeignKeyConstraint:
    name = op.f(f"fk_{table}_user_id_users")
    return sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=name, ondelete="CASCADE")


def upgrade() -> None:
    """Upgrade database schema."""
    # A database without a version was given the current tables when it was adopted.
    present = set(sa.inspect(op.get_bind()).get_table_names())
    if "deed_valuations" not in present:
        op.create_table(
            "deed_valuations",
            sa.Column("id", ID, nullable=False),
            sa.Column("user_id", ID, nullable=False),
            sa.Column("city", sa.String(length=120), nullable=False),
            sa.Column("street", sa.String(length=128), nullable=False),
            sa.Column("number", sa.String(length=16), nullable=False),
            sa.Column("area_sqm", sa.Float(), nullable=False),
            sa.Column("market", sa.String(length=10), nullable=False),
            sa.Column("valued_on", sa.Date(), nullable=False),
            sa.Column("county", sa.String(length=4), nullable=True),
            sa.Column("located", sa.Boolean(), nullable=False),
            sa.Column("deeds", sa.JSON(), nullable=False),
            sa.Column("left_out", sa.JSON(), nullable=False),
            sa.Column("share_token", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            _of_an_account("deed_valuations"),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_deed_valuations")),
        )
        op.create_index(op.f("ix_deed_valuations_user_id"), "deed_valuations", ["user_id"])
        op.create_index(
            op.f("ix_deed_valuations_share_token"), "deed_valuations", ["share_token"], unique=True
        )
    if "agent_brands" not in present:
        op.create_table(
            "agent_brands",
            sa.Column("user_id", ID, nullable=False),
            sa.Column("company", sa.String(length=200), nullable=True),
            sa.Column("person", sa.String(length=200), nullable=True),
            sa.Column("phone", sa.String(length=50), nullable=True),
            sa.Column("email", sa.String(length=255), nullable=True),
            sa.Column("logo", sa.LargeBinary(), nullable=True),
            _of_an_account("agent_brands"),
            sa.PrimaryKeyConstraint("user_id", name=op.f("pk_agent_brands")),
        )


def downgrade() -> None:
    """Downgrade database schema."""
    op.drop_table("agent_brands")
    op.drop_table("deed_valuations")
