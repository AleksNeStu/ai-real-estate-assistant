"""Everything the service holds about one account: hand it over, or delete it.

Both walk the tables that point at an account instead of naming them. A table
added later is in the export and in the deletion without a change here.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import Column, LargeBinary, Table, delete, func, or_, select, union_all, update
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from core.security_utils import sanitize_for_log
from db.agency_repos import close_what_nobody_owns
from db.database import Base
from db.models import (
    AgentProperty,
    AgentPropertyPhoto,
    AuditLogEntry,
    DocumentDB,
    Lead,
    MagicLinkToken,
    SignatureRequestDB,
    SignedDocumentDB,
    User,
)

logger = logging.getLogger(__name__)

AVATARS = Path("uploads/avatars")

# A copy of the data is not a copy of the keys.
_SECRET = re.compile(r"password|token|secret|hash|p256dh|^auth$|endpoint")


def _tables_of_an_account() -> Iterator[tuple[Table, list[Column[Any]]]]:
    """Every table with a row per account, and its columns that name one."""
    for table in Base.metadata.sorted_tables:
        owners = [
            column
            for column in table.columns
            if any(key.target_fullname == "users.id" for key in column.foreign_keys)
        ]
        if owners:
            yield table, owners


def _told(table: Any) -> list[Column[Any]]:
    """The columns that can be read. A picture is a file and not a line of a copy."""
    return [column for column in table.columns if not isinstance(column.type, LargeBinary)]


def _readable(row: Any) -> dict[str, Any]:
    return {name: value for name, value in row.items() if not _SECRET.search(name)}


async def export_account(session: AsyncSession, user: User) -> dict[str, Any]:
    """The account and every row that names it, table by table."""
    users = User.__table__
    account = (await session.execute(select(users).where(users.c.id == user.id))).mappings().one()
    data: dict[str, Any] = {"account": _readable(account)}
    for table, owners in _tables_of_an_account():
        mine = or_(*(owner == user.id for owner in owners))
        rows = (await session.execute(select(*_told(table)).where(mine))).mappings().all()
        if rows:
            data[table.name] = [_readable(row) for row in rows]
    # A photo belongs to a listing and names no account. The pictures themselves are
    # in the archive of the listings.
    photos = AgentPropertyPhoto.__table__
    listed = select(AgentProperty.id).where(AgentProperty.user_id == user.id)
    pictures = select(*_told(photos)).where(photos.c.property_id.in_(listed))
    rows = (await session.execute(pictures)).mappings().all()
    if rows:
        data[AgentPropertyPhoto.__tablename__] = [_readable(row) for row in rows]
    actions = select(AuditLogEntry.__table__).where(AuditLogEntry.actor_id == user.id)
    rows = (await session.execute(actions)).mappings().all()
    if rows:
        data["actions"] = [_readable(row) for row in rows]
    return data


async def delete_account(session: AsyncSession, user: User) -> list[Path]:
    """Delete the account and what belongs to it.

    The database takes the rows of the account with it. What a person left as a
    visitor is found by their address. A message sent to an agent stays in that
    agent's inbox. The record of actions stays, and nothing in it leads to the
    person any more. An agency they alone owned is closed; its people keep what is
    theirs.

    Returns the files to remove once the deletion is committed.
    """
    stored = union_all(
        select(DocumentDB.storage_path).where(DocumentDB.user_id == user.id),
        select(SignedDocumentDB.storage_path)
        .join(SignatureRequestDB, SignatureRequestDB.id == SignedDocumentDB.signature_request_id)
        .where(SignatureRequestDB.user_id == user.id),
    )
    files = [Path(path) for path in (await session.execute(stored)).scalars()]
    if user.avatar_url:
        files.append(AVATARS / Path(user.avatar_url).name)

    address = user.email.lower()
    await session.execute(
        delete(Lead).where(or_(Lead.user_id == user.id, func.lower(Lead.email) == address))
    )
    await session.execute(delete(MagicLinkToken).where(func.lower(MagicLinkToken.email) == address))
    mine = or_(AuditLogEntry.actor_id == user.id, func.lower(AuditLogEntry.actor_email) == address)
    await session.execute(
        update(AuditLogEntry).where(mine).values(actor_email=None, ip_address=None, user_agent=None)
    )
    await close_what_nobody_owns(session, user.id)
    if await session.scalar(delete(User).where(User.id == user.id).returning(User.id)):
        extensions.note_deleted_account(session, user)
    return files


def remove_files(files: list[Path]) -> None:
    """Remove the files of a deleted account. The account is gone either way."""
    for file in files:
        try:
            file.unlink(missing_ok=True)
        except OSError as exc:
            logger.error("A file of a deleted account is still there: %s", sanitize_for_log(exc))
