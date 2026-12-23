"""listings_are_found_without_accents

Revision ID: c1f7a3e9d5b8
Revises: b6d2f9a4c1e8
Create Date: 2026-12-23 15:00:00.000000

"""

import unicodedata
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c1f7a3e9d5b8"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "b6d2f9a4c1e8"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE, COLUMN = "agent_properties", "search_text"


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def upgrade() -> None:
    """Upgrade database schema."""
    database = op.get_bind()
    # A database without a version was given the current columns when it was adopted.
    if COLUMN not in {column["name"] for column in sa.inspect(database).get_columns(TABLE)}:
        op.add_column(TABLE, sa.Column(COLUMN, sa.Text(), nullable=True))
    words: list[sa.ColumnClause[str]] = [
        sa.column(name) for name in ("title", "address", "city", "district", "reference")
    ]
    table = sa.table(TABLE, sa.column("id"), sa.column(COLUMN), *words)
    for row in database.execute(sa.select(table.c.id, *words)).all():
        text = "\n".join(_fold(value or "") for value in row[1:])
        database.execute(sa.update(table).where(table.c.id == row.id).values({COLUMN: text}))


def downgrade() -> None:
    """Downgrade database schema."""
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.drop_column(COLUMN)
