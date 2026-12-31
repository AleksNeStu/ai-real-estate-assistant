"""The database keeps the workspaces apart, so that a query which forgets to ask whose a row is finds nothing.

PostgreSQL only; a SQLite installation is one person or one office and works as before.

A request of a signed-in person runs, transaction by transaction, as a role that row level security applies to
(`ROLE`), with that person's id in a setting. The role cannot sign in and owns nothing. Everything else keeps the
role of the connection, on purpose and by name: jobs, migrations, the holder of a shared link, the administrator.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import Connection, event, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

ROLE = "app_rows"
PERSON = "app.user_id"

_ME = f"current_setting('{PERSON}', true)"

# Mine, and nobody else's.
MINE = f"user_id = {_ME}"

# Mine, or of somebody in my agency: what colleagues see of each other and an owner hands over.
OF_MY_AGENCY = (
    f"({MINE} OR user_id IN (SELECT theirs.user_id FROM agency_members AS mine"
    " JOIN agency_members AS theirs ON theirs.agency_id = mine.agency_id"
    f" WHERE mine.user_id = {_ME}))"
)

# Which rows of which table a person may read and write. A photo goes with its listing: the subquery is
# itself held to the rule of the listings.
RULES: dict[str, str] = {
    "agent_properties": OF_MY_AGENCY,
    "agent_property_photos": "property_id IN (SELECT id FROM agent_properties)",
    **dict.fromkeys(
        (
            "agent_brands",
            "client_notes",
            "clients",
            "cma_reports",
            "collections",
            "deed_valuations",
            "document_templates",
            "documents",
            "favorites",
            "filter_presets",
            "saved_searches",
            "shortlist_items",
            "shortlists",
            "signature_requests",
        ),
        MINE,
    ),
}

# Read, but never written: a colleague's listing already put on a list of mine stays on it after I leave the agency.
ALSO_READ: dict[str, str] = {
    "agent_properties": f"id IN (SELECT property_id FROM shortlist_items WHERE {MINE})",
}


def protect(connection: Connection, table: str, rule: str, also_read: str | None = None) -> None:
    """Let the signed-in person see and write only the rows `rule` names. An extension protects its own tables with it."""
    if connection.dialect.name != "postgresql":
        return
    statements = [
        f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY',
        f'DROP POLICY IF EXISTS keep_apart ON "{table}"',
        f'CREATE POLICY keep_apart ON "{table}" USING ({rule}) WITH CHECK ({rule})',
        f'DROP POLICY IF EXISTS also_read ON "{table}"',
    ]
    if also_read:
        statements.append(f'CREATE POLICY also_read ON "{table}" FOR SELECT USING ({also_read})')
    for statement in statements:
        connection.execute(text(statement))


def install(connection: Connection) -> None:
    """Create the role, give it what the application may do, and protect the tables. Safe to run again."""
    if connection.dialect.name != "postgresql":
        return
    may_create = connection.scalar(
        text("SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = current_user")
    )
    exists = connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": ROLE})
    if not exists and not may_create:
        logger.warning(
            "The database user may not create the role %s, so the database does not keep workspaces apart.",
            ROLE,
        )
    else:
        schema = connection.scalar(text("SELECT quote_ident(current_schema())"))
        if not exists:
            # The role belongs to the whole server: another database may be creating it right now.
            connection.execute(
                text(
                    f"DO $$ BEGIN CREATE ROLE {ROLE} NOLOGIN;"
                    " EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$"
                )
            )
        for statement in (
            f"GRANT {ROLE} TO CURRENT_USER",
            f"GRANT USAGE ON SCHEMA {schema} TO {ROLE}",
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO {ROLE}",
            f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {ROLE}",
            # What a later migration creates, here or in an extension.
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROLE}",
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT USAGE, SELECT ON SEQUENCES TO {ROLE}",
        ):
            connection.execute(text(statement))
    for table, rule in RULES.items():
        protect(connection, table, rule, ALSO_READ.get(table))


_TAKE_THE_ROLE = text(
    f"SELECT set_config('{PERSON}', :person, true), set_config('role', '{ROLE}', true)"
    f" WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROLE}'"
    " AND pg_has_role(current_user, oid, 'MEMBER'))"
)


@event.listens_for(Session, "after_begin")
def _again(session: Session, transaction: Any, connection: Connection) -> None:
    """Every transaction of a session that acts for a person starts as that person."""
    person = session.info.get(PERSON)
    if person and connection.dialect.name == "postgresql":
        connection.execute(_TAKE_THE_ROLE, {"person": person})


async def act_for(session: AsyncSession, person: str) -> None:
    """Hold this session to one person's rows, from the transaction that is open now on."""
    session.info[PERSON] = person
    if session.in_transaction() and session.get_bind().dialect.name == "postgresql":
        await session.execute(_TAKE_THE_ROLE, {"person": person})
