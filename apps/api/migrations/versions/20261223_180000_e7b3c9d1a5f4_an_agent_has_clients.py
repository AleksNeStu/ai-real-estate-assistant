"""an_agent_has_clients

Revision ID: e7b3c9d1a5f4
Revises: d4a8e2f6b9c3
Create Date: 2026-12-23 18:00:00.000000

"""

import unicodedata
from datetime import UTC, datetime
from typing import Any, Sequence, Union
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7b3c9d1a5f4"  # pragma: allowlist secret - alembic revision id, not a credential
down_revision: Union[str, None] = "d4a8e2f6b9c3"  # pragma: allowlist secret - the one before
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ID = sa.String(length=36)
MOMENT = sa.DateTime(timezone=True)
REQUESTS = {
    # table: the name, the address, the number, and the states nobody answered yet
    "agent_inquiries": ("name", "email", "phone", ("new", "read")),
    "viewing_appointments": ("client_name", "client_email", "client_phone", ("requested",)),
}


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def _owner(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete="CASCADE"
    )


def _create_tables(present: set[str]) -> None:
    if "clients" not in present:
        op.create_table(
            "clients",
            sa.Column("id", ID, nullable=False),
            sa.Column("user_id", ID, nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=True),
            sa.Column("phone", sa.String(length=50), nullable=True),
            sa.Column("status", sa.String(length=10), nullable=False),
            sa.Column("next_step", sa.String(length=300), nullable=True),
            sa.Column("next_on", sa.Date(), nullable=True),
            sa.Column("search_text", sa.Text(), nullable=False),
            sa.Column("created_at", MOMENT, nullable=False),
            sa.Column("updated_at", MOMENT, nullable=False),
            sa.CheckConstraint(
                "status <> 'open' OR next_on IS NOT NULL", name=op.f("ck_clients_open_has_a_day")
            ),
            _owner("clients", "user_id", "users"),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_clients")),
        )
        op.create_index("ix_clients_user_next", "clients", ["user_id", "status", "next_on"])
    if "client_notes" not in present:
        op.create_table(
            "client_notes",
            sa.Column("id", ID, nullable=False),
            sa.Column("user_id", ID, nullable=False),
            sa.Column("client_id", ID, nullable=False),
            sa.Column("kind", sa.String(length=10), nullable=False),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("created_at", MOMENT, nullable=False),
            _owner("client_notes", "user_id", "users"),
            _owner("client_notes", "client_id", "clients"),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_client_notes")),
        )
        for column in ("user_id", "client_id"):
            op.create_index(op.f(f"ix_client_notes_{column}"), "client_notes", [column])


def _give_everybody_a_card(database: sa.Connection) -> None:
    """Whoever waits for an answer gets a card with today as its day.

    So does whoever has a viewing ahead. What they sent before goes on the same card.
    A person nobody owes an answer gets none: the agent did not ask for a list of
    everybody who ever wrote.
    """
    now = datetime.now(UTC)
    viewings = sa.table(
        "viewing_appointments",
        sa.column("id"),
        sa.column("status"),
        sa.column("confirmed_datetime", MOMENT),
    )
    ahead: set[str] = set(
        database.scalars(
            sa.select(viewings.c.id).where(
                viewings.c.status == "confirmed", viewings.c.confirmed_datetime >= now
            )
        )
    )
    profiles = sa.table("agent_profiles", sa.column("id"), sa.column("user_id"))
    clients = sa.table(
        "clients",
        sa.column("id"),
        sa.column("user_id"),
        sa.column("name"),
        sa.column("email"),
        sa.column("phone"),
        sa.column("status"),
        sa.column("next_on", sa.Date()),
        sa.column("search_text"),
        sa.column("created_at", MOMENT),
        sa.column("updated_at", MOMENT),
    )
    cards: dict[tuple[str, str], str] = {}
    sent: list[tuple[Any, str, tuple[str, str]]] = []
    for name, (person, email, phone, waiting) in REQUESTS.items():
        table = sa.table(
            name,
            *(
                sa.column(c)
                for c in ("id", "agent_id", "client_id", "status", person, email, phone)
            ),
        )
        rows = database.execute(
            sa.select(
                table.c.id,
                profiles.c.user_id,
                table.c.status,
                table.c[person],
                table.c[email],
                table.c[phone],
            )
            .join(profiles, profiles.c.id == table.c.agent_id)
            .where(table.c.client_id.is_(None))
        ).all()
        for request, agent, state, who, address, number in rows:
            key = (agent, address.lower())
            sent.append((table, request, key))
            if (state not in waiting and request not in ahead) or key in cards:
                continue
            cards[key] = str(uuid4())
            digits = "".join(ch for ch in number or "" if ch.isdigit())
            database.execute(
                sa.insert(clients).values(
                    id=cards[key],
                    user_id=agent,
                    name=who,
                    email=address,
                    phone=number,
                    status="open",
                    next_on=now.date(),
                    search_text="\n".join((_fold(who), _fold(address), digits)),
                    created_at=now,
                    updated_at=now,
                )
            )
    for table, request, key in sent:
        if key in cards:
            database.execute(
                sa.update(table).where(table.c.id == request).values(client_id=cards[key])
            )


def upgrade() -> None:
    """Upgrade database schema."""
    database = op.get_bind()
    present = sa.inspect(database)
    _create_tables(set(present.get_table_names()))
    for table in REQUESTS:
        # A database without a version was given the current columns when it was adopted.
        if "client_id" in {column["name"] for column in present.get_columns(table)}:
            continue
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("client_id", ID, nullable=True))
            batch_op.create_foreign_key(
                op.f(f"fk_{table}_client_id_clients"),
                "clients",
                ["client_id"],
                ["id"],
                ondelete="CASCADE",
            )
            batch_op.create_index(op.f(f"ix_{table}_client_id"), ["client_id"])
    _give_everybody_a_card(database)
    # Whoever has the public page of an agent is one. Without the role, the messages
    # that page brings had nowhere to be read.
    users = sa.table("users", sa.column("id"), sa.column("role"))
    profiles = sa.table("agent_profiles", sa.column("user_id"))
    database.execute(
        sa.update(users)
        .where(users.c.role == "user", users.c.id.in_(sa.select(profiles.c.user_id)))
        .values(role="agent")
    )


def downgrade() -> None:
    """Downgrade database schema."""
    for table in REQUESTS:
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_index(op.f(f"ix_{table}_client_id"))
            batch_op.drop_constraint(op.f(f"fk_{table}_client_id_clients"), type_="foreignkey")
            batch_op.drop_column("client_id")
    op.drop_table("client_notes")
    op.drop_table("clients")
