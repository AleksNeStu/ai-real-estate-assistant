"""The append-only audit log lets its writer seal the entry it has just inserted.

The function of c8a1f4d6e9b3 refused that second step, so no entry was written where it ran.

Revision ID: e5b2c9a7d4f1
Revises: c8a1f4d6e9b3
"""

from alembic import op

from db.row_rules import keep_the_log

revision = "e5b2c9a7d4f1"  # pragma: allowlist secret
down_revision = "c8a1f4d6e9b3"  # pragma: allowlist secret
branch_labels = None
depends_on = None


def upgrade() -> None:
    keep_the_log(op.get_bind())


def downgrade() -> None:
    """Nothing to take back: the earlier function refused every write."""
