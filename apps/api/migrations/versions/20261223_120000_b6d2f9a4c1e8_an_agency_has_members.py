"""an_agency_has_members

Revision ID: b6d2f9a4c1e8
Revises: f5a1c8e3d7b2
Create Date: 2026-12-23 12:00:00.000000

"""

from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b6d2f9a4c1e8"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "f5a1c8e3d7b2"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ID = sa.String(length=36)
MOMENT = sa.DateTime(timezone=True)


def _create(table: str, owners: dict[str, str], *columns: sa.Column[Any]) -> bool:
    """Create the table with its foreign keys, unless the database has it already."""
    if sa.inspect(op.get_bind()).has_table(table):
        return False
    op.create_table(
        table,
        sa.Column("id", ID, nullable=False),
        *(sa.Column(column, ID, nullable=False) for column in owners),
        *columns,
        *(
            sa.ForeignKeyConstraint(
                [column],
                [f"{target}.id"],
                name=op.f(f"fk_{table}_{column}_{target}"),
                ondelete="CASCADE",
            )
            for column, target in owners.items()
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    )
    return True


def _index(table: str, column: str, unique: bool = False) -> None:
    op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=unique)


def upgrade() -> None:
    """Upgrade database schema."""
    _create(
        "agencies",
        {},
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("created_at", MOMENT, nullable=False),
    )
    if _create(
        "agency_members",
        {"agency_id": "agencies", "user_id": "users"},
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("created_at", MOMENT, nullable=False),
    ):
        _index("agency_members", "agency_id")
        _index("agency_members", "user_id", unique=True)
    if _create(
        "agency_invitations",
        {"agency_id": "agencies", "invited_by": "agency_members"},
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", MOMENT, nullable=False),
        sa.Column("created_at", MOMENT, nullable=False),
    ):
        _index("agency_invitations", "agency_id")
        _index("agency_invitations", "invited_by")
        _index("agency_invitations", "token_hash", unique=True)


def downgrade() -> None:
    """Downgrade database schema."""
    for table in ("agency_invitations", "agency_members", "agencies"):
        op.drop_table(table)
