"""a_client_looks_for_something

Revision ID: f9c4d2b8e6a1
Revises: e7b3c9d1a5f4
Create Date: 2026-12-23 20:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f9c4d2b8e6a1"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "e7b3c9d1a5f4"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FOREIGN_KEY = "fk_shortlists_client_id_clients"
INDEX = "ix_shortlists_client_id"


def upgrade() -> None:
    """Upgrade database schema."""
    # A database without a version was given the current columns when it was adopted.
    present = sa.inspect(op.get_bind())
    known = {column["name"] for column in present.get_columns("clients")}
    if "wants" not in known:
        op.add_column("clients", sa.Column("wants", sa.JSON(), nullable=True))
    if "planned_at" not in known:
        op.add_column("clients", sa.Column("planned_at", sa.DateTime(timezone=True)))
    if "client_id" not in {column["name"] for column in present.get_columns("shortlists")}:
        with op.batch_alter_table("shortlists") as batch_op:
            batch_op.add_column(sa.Column("client_id", sa.String(length=36), nullable=True))
            batch_op.create_foreign_key(
                FOREIGN_KEY, "clients", ["client_id"], ["id"], ondelete="CASCADE"
            )
            batch_op.create_index(INDEX, ["client_id"])


def downgrade() -> None:
    """Downgrade database schema."""
    with op.batch_alter_table("shortlists") as batch_op:
        batch_op.drop_index(INDEX)
        batch_op.drop_constraint(FOREIGN_KEY, type_="foreignkey")
        batch_op.drop_column("client_id")
    op.drop_column("clients", "planned_at")
    op.drop_column("clients", "wants")
