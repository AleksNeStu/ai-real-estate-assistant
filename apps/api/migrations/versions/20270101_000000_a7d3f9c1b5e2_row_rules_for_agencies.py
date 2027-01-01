"""Agencies, their people and their links have row rules; an agent profile is written by its agent only.

Revision ID: a7d3f9c1b5e2
Revises: e5b2c9a7d4f1
"""

from alembic import op
from sqlalchemy import text

from db.row_rules import install

revision = "a7d3f9c1b5e2"  # pragma: allowlist secret
down_revision = "e5b2c9a7d4f1"  # pragma: allowlist secret
branch_labels = None
depends_on = None

_TABLES = ("agencies", "agency_members", "agency_invitations", "agent_profiles")


def upgrade() -> None:
    install(op.get_bind())


def downgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for table in _TABLES:
        for policy in ("keep_apart", "system_work", "also_read"):
            connection.execute(text(f'DROP POLICY IF EXISTS {policy} ON "{table}"'))
        connection.execute(text(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY'))
        connection.execute(text(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY'))
