"""saved_searches_remember_what_was_told

Revision ID: a8d1f4b7c2e6
Revises: f3a6c8e1b5d7
Create Date: 2026-12-22 20:00:00.000000

"""

from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a8d1f4b7c2e6"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "f3a6c8e1b5d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS: dict[str, sa.types.TypeEngine[Any]] = {
    "alert_seen": sa.JSON(),
    "alert_checked_at": sa.DateTime(timezone=True),
}


def upgrade() -> None:
    """Upgrade database schema."""
    # A database without a version was given the current columns when it was adopted.
    present = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("saved_searches")}
    for name, kind in COLUMNS.items():
        if name not in present:
            op.add_column("saved_searches", sa.Column(name, kind, nullable=True))


def downgrade() -> None:
    """Downgrade database schema."""
    with op.batch_alter_table("saved_searches") as batch_op:
        for name in COLUMNS:
            batch_op.drop_column(name)
