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

# Nobody named is nobody's row: an empty setting is no person.
_ME = f"NULLIF(current_setting('{PERSON}', true), '')"


def mine(column: str = "user_id") -> str:
    """Rows of the signed-in person, and nobody else's."""
    return f"{column} = {_ME}"


def of_my_agency(column: str = "user_id") -> str:
    """Theirs, or of somebody in their agency: what colleagues see of each other and an owner hands over."""
    return (
        f"({mine(column)} OR {column} IN (SELECT theirs.user_id FROM agency_members AS mine"
        " JOIN agency_members AS theirs ON theirs.agency_id = mine.agency_id"
        f" WHERE mine.user_id = {_ME}))"
    )


# Which rows of which table a person may read and write. A photo goes with its listing: the subquery is
# itself held to the rule of the listings. What two sides share (enquiries, viewings, leads) has no rule here.
RULES: dict[str, str] = {
    "agent_properties": of_my_agency(),
    "agent_property_photos": "property_id IN (SELECT id FROM agent_properties)",
    # A manager's figures are made of the colleagues' rows.
    **dict.fromkeys(("agent_goals", "commissions", "deals"), of_my_agency("agent_id")),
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
            "knowledge_chunks",
            "saved_searches",
            "shortlist_items",
            "shortlists",
            "signature_requests",
        ),
        mine(),
    ),
}

# Read, but never written: a colleague's listing already put on a list of mine stays on it after I leave the agency.
ALSO_READ: dict[str, str] = {
    "agent_properties": f"id IN (SELECT property_id FROM shortlist_items WHERE {mine()})",
}


def protect(connection: Connection, table: str, rule: str, also_read: str | None = None) -> None:
    """Let the signed-in person see and write only the rows `rule` names. An extension protects its own tables with it."""
    if connection.dialect.name != "postgresql":
        return
    statements = [
        f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY',
        f'DROP POLICY IF EXISTS keep_apart ON "{table}"',
        f'CREATE POLICY keep_apart ON "{table}" USING ({rule}) WITH CHECK ({rule})',
        # The rules hold for the owner of the table too, so its own work is named and not silent.
        f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY',
        f'DROP POLICY IF EXISTS system_work ON "{table}"',
        f'CREATE POLICY system_work ON "{table}" TO CURRENT_USER USING (true) WITH CHECK (true)',
        f'DROP POLICY IF EXISTS also_read ON "{table}"',
    ]
    if also_read:
        statements.append(f'CREATE POLICY also_read ON "{table}" FOR SELECT USING ({also_read})')
    for statement in statements:
        connection.execute(text(statement))


def install(connection: Connection) -> None:
    """Create the role, give it what the application may do, and protect the tables. Safe to run again.

    A database user that may not create roles gets the rules without the role. Its administrator creates it
    once (`CREATE ROLE app_rows NOLOGIN; GRANT app_rows TO <the user>;`) with the same grants as below.
    """
    if connection.dialect.name != "postgresql":
        return
    may_create = connection.scalar(
        text("SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = current_user")
    )
    if may_create:
        # The role belongs to the whole server: another database may be creating it right now.
        connection.execute(
            text(
                f"DO $$ BEGIN CREATE ROLE {ROLE} NOLOGIN;"
                " EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$"
            )
        )
    member = connection.scalar(
        text("SELECT pg_has_role(current_user, oid, 'MEMBER') FROM pg_roles WHERE rolname = :role"),
        {"role": ROLE},
    )
    if not member and not may_create:
        logger.warning(
            "The database user may not create or join the role %s, so the database does not keep"
            " workspaces apart until its administrator does that.",
            ROLE,
        )
    else:
        schema = connection.scalar(text("SELECT quote_ident(current_schema())"))
        statements = [] if member else [f"GRANT {ROLE} TO CURRENT_USER"]
        statements += [
            f"GRANT USAGE ON SCHEMA {schema} TO {ROLE}",
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO {ROLE}",
            f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {ROLE}",
            # What a later migration creates, here or in an extension.
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROLE}",
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT USAGE, SELECT ON SEQUENCES TO {ROLE}",
        ]
        for statement in statements:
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
    if not isinstance(session, AsyncSession):
        return  # a stand-in without a database has nothing to hold
    session.info[PERSON] = person
    if session.in_transaction() and session.get_bind().dialect.name == "postgresql":
        await session.execute(_TAKE_THE_ROLE, {"person": person})
