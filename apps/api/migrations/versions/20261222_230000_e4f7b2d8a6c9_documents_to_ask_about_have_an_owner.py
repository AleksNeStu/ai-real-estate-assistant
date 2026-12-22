"""documents_to_ask_about_have_an_owner

Revision ID: e4f7b2d8a6c9
Revises: d9e3a7c5b1f2
Create Date: 2026-12-22 23:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4f7b2d8a6c9"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "d9e3a7c5b1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "knowledge_chunks"


def upgrade() -> None:
    """Upgrade database schema."""
    if sa.inspect(op.get_bind()).has_table(TABLE):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("visitor", sa.String(length=64), nullable=True),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_knowledge_chunks_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_chunks")),
    )
    op.create_index(op.f("ix_knowledge_chunks_user_id"), TABLE, ["user_id"], unique=False)
    op.create_index(op.f("ix_knowledge_chunks_visitor"), TABLE, ["visitor"], unique=False)


def downgrade() -> None:
    """Downgrade database schema."""
    op.drop_table(TABLE)
