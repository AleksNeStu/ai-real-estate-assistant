"""The database keeps the workspaces apart, so that a query which forgets to ask whose a row is finds nothing.

PostgreSQL only; a SQLite installation is one person or one office and works as before.

A request of a signed-in person runs, transaction by transaction, as a role that row level security applies to
(`ROLE`), with that person's id in a setting. The role cannot sign in and owns nothing. Everything else keeps the
role of the connection, on purpose and by name: jobs, migrations, the holder of a shared link, the administrator.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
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


# A contact the person left before they had an account is theirs as well: they may take it out or erase it.
_MY_ADDRESS = f"lower(email) = (SELECT lower(users.email) FROM users WHERE users.id = {_ME})"
# A message has two sides: whoever sent it, and the agent it was sent to (with the agency).
_BETWEEN_TWO = f"({mine()} OR agent_id IN (SELECT id FROM agent_profiles WHERE {of_my_agency()}))"
_OF_A_LEAD = "lead_id IN (SELECT id FROM leads)"

# The agencies of the signed-in person. The table of the members cannot ask itself (PostgreSQL refuses a rule
# that reads its own table), so a function that runs as the owner of the tables answers.
_AGENCIES = (
    "CREATE OR REPLACE FUNCTION agencies_of_the_person() RETURNS SETOF varchar"
    " LANGUAGE sql STABLE SECURITY DEFINER SET search_path FROM CURRENT AS"
    f" $$ SELECT agency_id FROM agency_members WHERE user_id = {_ME} $$"
)
_IN_MY_AGENCY = "IN (SELECT agencies_of_the_person())"

# Which rows of which table a person may read and write. A photo goes with its listing: the subquery is
# itself held to the rule of the listings.
RULES: dict[str, str] = {
    # Who belongs to whom. Opening an agency and joining one is the application's own work (`as_the_system`).
    "agencies": f"id {_IN_MY_AGENCY}",
    **dict.fromkeys(("agency_members", "agency_invitations"), f"agency_id {_IN_MY_AGENCY}"),
    # The directory of agents is read by everybody and written by the agent, or a colleague.
    "agent_profiles": of_my_agency(),
    "agent_properties": of_my_agency(),
    "agent_property_photos": "property_id IN (SELECT id FROM agent_properties)",
    **dict.fromkeys(("agent_inquiries", "viewing_appointments"), _BETWEEN_TWO),
    # A lead is read by whom it is assigned to. The assignments name no lead's rule, or each would ask the other.
    "leads": (
        f"({mine()} OR {_MY_ADDRESS}"
        f" OR id IN (SELECT lead_id FROM agent_assignments WHERE {mine('agent_id')}))"
    ),
    "agent_assignments": (
        f"({mine('agent_id')} OR {mine('assigned_by')} OR {mine('unassigned_by')})"
    ),
    **dict.fromkeys(("lead_interactions", "lead_scores"), _OF_A_LEAD),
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
    "agent_profiles": "true",
    # Ids and roles. The application asks who is in another agency, to leave what they took with them.
    "agency_members": "true",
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


# An entry of the audit log is written once. Two changes are left: the writer seals the entry it has just
# inserted with an empty hash (its link and its time), and the erasure of an account may blank the contact
# fields the hash does not cover.
_APPEND_ONLY = (
    """
    CREATE OR REPLACE FUNCTION audit_log_is_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_OP = 'UPDATE' AND OLD.entry_hash = ''
           AND (to_jsonb(NEW) - 'prev_hash' - 'entry_hash' - 'created_at')
             = (to_jsonb(OLD) - 'prev_hash' - 'entry_hash' - 'created_at')
        THEN
            RETURN NEW;
        END IF;
        IF TG_OP = 'UPDATE'
           AND (to_jsonb(NEW) - 'actor_email' - 'ip_address' - 'user_agent')
             = (to_jsonb(OLD) - 'actor_email' - 'ip_address' - 'user_agent')
           AND (NEW.actor_email IS NULL OR NEW.actor_email IS NOT DISTINCT FROM OLD.actor_email)
           AND (NEW.ip_address IS NULL OR NEW.ip_address IS NOT DISTINCT FROM OLD.ip_address)
           AND (NEW.user_agent IS NULL OR NEW.user_agent IS NOT DISTINCT FROM OLD.user_agent)
        THEN
            RETURN NEW;
        END IF;
        RAISE EXCEPTION 'the audit log is append-only';
    END $$
    """,
    "DROP TRIGGER IF EXISTS append_only ON audit_log_entries",
    "CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON audit_log_entries"
    " FOR EACH ROW EXECUTE FUNCTION audit_log_is_append_only()",
)


def keep_the_log(connection: Connection) -> None:
    """Refuse a change to, or a removal of, what the audit log holds."""
    if connection.dialect.name != "postgresql":
        return
    for statement in _APPEND_ONLY:
        connection.execute(text(statement))
    if connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": ROLE}):
        connection.execute(text(f"REVOKE DELETE ON audit_log_entries FROM {ROLE}"))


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
    connection.execute(text(_AGENCIES))
    for table, rule in RULES.items():
        protect(connection, table, rule, ALSO_READ.get(table))
    keep_the_log(connection)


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


@asynccontextmanager
async def as_the_system(session: AsyncSession) -> AsyncIterator[None]:
    """Do the application's own work on what is not the person's, such as letting them into an agency.

    Inside the block the session has the role of the connection, also after a commit and in a block inside this
    one. A failure ends the transaction, and the next one starts as the person again.
    """
    person = session.info.pop(PERSON, None) if isinstance(session, AsyncSession) else None
    held = bool(person) and session.get_bind().dialect.name == "postgresql"
    try:
        if held:
            await session.execute(text("SELECT set_config('role', 'none', true)"))
        yield
    finally:
        if person:
            session.info[PERSON] = person
    if held:
        await session.execute(_TAKE_THE_ROLE, {"person": person})


async def act_for(session: AsyncSession, person: str) -> None:
    """Hold this session to one person's rows, from the transaction that is open now on."""
    if not isinstance(session, AsyncSession):
        return  # a stand-in without a database has nothing to hold
    session.info[PERSON] = person
    if session.in_transaction() and session.get_bind().dialect.name == "postgresql":
        await session.execute(_TAKE_THE_ROLE, {"person": person})
