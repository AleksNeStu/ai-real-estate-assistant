"""a_listing_has_photos

Revision ID: d4a8e2f6b9c3
Revises: c1f7a3e9d5b8
Create Date: 2026-12-23 16:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4a8e2f6b9c3"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "c1f7a3e9d5b8"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "agent_property_photos"


def upgrade() -> None:
    """Upgrade database schema."""
    # A database without a version was given the current tables when it was adopted.
    if sa.inspect(op.get_bind()).has_table(TABLE):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("property_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("large", sa.LargeBinary(), nullable=False),
        sa.Column("small", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["agent_properties.id"],
            name=op.f(f"fk_{TABLE}_property_id_agent_properties"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
    )
    op.create_index(op.f(f"ix_{TABLE}_property_id"), TABLE, ["property_id"])


def downgrade() -> None:
    """Downgrade database schema."""
    op.drop_table(TABLE)
