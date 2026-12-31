"""row_rules

Revision ID: b4d9e1f7a2c8
Revises: a7e1d5c9b3f2
Create Date: 2026-12-31 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

from db.row_rules import RULES, install

# revision identifiers, used by Alembic.
revision: str = "b4d9e1f7a2c8"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "a7e1d5c9b3f2"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """The database keeps the workspaces apart. The previous release keeps working: it never takes the role."""
    install(op.get_bind())


def downgrade() -> None:
    """Take the rules off again."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in RULES:
        op.execute(f'DROP POLICY IF EXISTS also_read ON "{table}"')
        op.execute(f'DROP POLICY IF EXISTS keep_apart ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
