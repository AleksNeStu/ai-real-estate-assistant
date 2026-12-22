"""an_audit_entry_outlives_its_account

Revision ID: d9e3a7c5b1f2
Revises: c7b2e9d4a1f8
Create Date: 2026-12-22 22:00:00.000000

The hash of an audit entry covers the id of its actor. The foreign key emptied
that id when the account was deleted, and the entry then looked tampered with.

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d9e3a7c5b1f2"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "c7b2e9d4a1f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "audit_log_entries"
CONSTRAINT = "fk_audit_log_entries_actor_id_users"


def upgrade() -> None:
    """Upgrade database schema."""
    if not sa.inspect(op.get_bind()).get_foreign_keys(TABLE):
        return
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.drop_constraint(CONSTRAINT, type_="foreignkey")


def downgrade() -> None:
    """Downgrade database schema."""
    # The entries of deleted accounts name nobody the key could point at.
    op.execute(
        "UPDATE audit_log_entries SET actor_id = NULL WHERE actor_id NOT IN (SELECT id FROM users)"
    )
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.create_foreign_key(CONSTRAINT, "users", ["actor_id"], ["id"], ondelete="SET NULL")
