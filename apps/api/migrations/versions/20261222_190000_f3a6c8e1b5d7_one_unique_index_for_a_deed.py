"""one_unique_index_for_a_deed

Revision ID: f3a6c8e1b5d7
Revises: e2b9d4f6a1c3
Create Date: 2026-12-22 19:00:00.000000

The register's external id was guarded twice on a migrated database: by a
unique constraint, and by an ordinary index next to it. The model asks for one
unique index, and a database the application created itself already has it.

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3a6c8e1b5d7"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "e2b9d4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "property_transactions"
INDEX = "ix_property_transactions_external_id"
CONSTRAINT = "uq_property_transactions_external_id"


def _index_is_unique() -> bool:
    indexes = sa.inspect(op.get_bind()).get_indexes(TABLE)
    return any(index["name"] == INDEX and index["unique"] for index in indexes)


def upgrade() -> None:
    """Upgrade database schema."""
    if _index_is_unique():
        return
    op.drop_index(INDEX, table_name=TABLE)
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.drop_constraint(CONSTRAINT, type_="unique")
    op.create_index(INDEX, TABLE, ["external_id"], unique=True)


def downgrade() -> None:
    """Downgrade database schema."""
    op.drop_index(INDEX, table_name=TABLE)
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.create_unique_constraint(CONSTRAINT, ["external_id"])
    op.create_index(INDEX, TABLE, ["external_id"], unique=False)
