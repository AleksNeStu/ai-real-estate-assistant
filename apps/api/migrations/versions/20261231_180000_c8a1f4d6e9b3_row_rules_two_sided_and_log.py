"""Row rules for leads and the messages between two sides; the audit log becomes append-only.

The log refuses DELETE and UPDATE by a trigger (the erasure of an account may blank the contact fields),
and the role of a request loses DELETE on it (REVOKE).

Revision ID: c8a1f4d6e9b3
Revises: b4d9e1f7a2c8
"""

from alembic import op

from db.row_rules import install

revision = "c8a1f4d6e9b3"  # pragma: allowlist secret
down_revision = "b4d9e1f7a2c8"  # pragma: allowlist secret
branch_labels = None
depends_on = None

_TABLES = (
    "agent_inquiries",
    "viewing_appointments",
    "leads",
    "agent_assignments",
    "lead_interactions",
    "lead_scores",
)


def upgrade() -> None:
    install(op.get_bind())


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP TRIGGER IF EXISTS append_only ON audit_log_entries")
    op.execute("DROP FUNCTION IF EXISTS audit_log_is_append_only()")
    for table in _TABLES:
        for policy in ("keep_apart", "system_work", "also_read"):
            op.execute(f'DROP POLICY IF EXISTS {policy} ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
