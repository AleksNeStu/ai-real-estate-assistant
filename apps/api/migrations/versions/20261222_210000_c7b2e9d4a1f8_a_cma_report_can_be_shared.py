"""a_cma_report_can_be_shared

Revision ID: c7b2e9d4a1f8
Revises: a8d1f4b7c2e6
Create Date: 2026-12-22 21:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7b2e9d4a1f8"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "a8d1f4b7c2e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX = "ix_cma_reports_share_token"


def upgrade() -> None:
    """Upgrade database schema."""
    # A database without a version was given the current columns when it was adopted.
    present = sa.inspect(op.get_bind())
    if "share_token" not in {column["name"] for column in present.get_columns("cma_reports")}:
        op.add_column("cma_reports", sa.Column("share_token", sa.String(64), nullable=True))
    if INDEX not in {index["name"] for index in present.get_indexes("cma_reports")}:
        op.create_index(INDEX, "cma_reports", ["share_token"], unique=True)


def downgrade() -> None:
    """Downgrade database schema."""
    op.drop_index(INDEX, table_name="cma_reports")
    with op.batch_alter_table("cma_reports") as batch_op:
        batch_op.drop_column("share_token")
