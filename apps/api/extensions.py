"""Packages a distribution adds to the service, without a change to its files.

`EXTENSIONS=package,other.package` names them. A package has

- `register(app)`, which mounts its routers;
- its tables on `db.database.Base`, imported when the package is imported;
- a `migrations/` folder, when it has tables. Its revisions form a chain of
  their own, kept in a version table of their own, so neither side has to know
  the other's;
- `account_created(account)`, `account_deleted(account)` and
  `agency_closed(agency)`, when it wants to hear of them. They run after the
  commit and beside the answer: the visitor does not wait for them, and an error
  in one is only logged;
- `may_open_agency(session, user)` and `may_join_agency(session, agency_id,
  user)`, when it decides that. With the first an installation can have several
  agencies. They run inside the request, before anything of it is written, and
  one at a time: while one person is being asked about, nobody else opens an
  agency, or joins the same one. An error in one is a refusal;
- `jobs`, a sequence of `Job`, when it has periodic work;
- `may_mail(address)`, when some addresses are not written to (a letter bounced,
  or was reported), and `mail_failed(subject)`, when somebody has to hear of a
  letter that could not be sent;
- `required_settings`, the names of the environment variables it cannot work
  without. The start names those that are empty.
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from fastapi import FastAPI
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession

import db.models  # noqa: F401 - the application's own tables come first
from core.security_utils import sanitize_for_log
from db.database import Base

logger = logging.getLogger(__name__)

# How long an extension may work on what it was told before it is stopped.
EVENT_TIMEOUT_SECONDS = 30.0

_NOTES = "to_tell"
_CREATED = "account_created"

# asyncio keeps only a weak reference to a task, so the ones under way are kept here.
being_told: set[asyncio.Task[None]] = set()


@dataclass(frozen=True)
class Account:
    """An account, new or deleted, as plain data: nothing of the request's session leaves it."""

    id: str
    email: str
    role: str
    language: str | None


@dataclass(frozen=True)
class Agency:
    """An agency that closed. Its people and its links went with it."""

    id: str


@dataclass(frozen=True)
class Job:
    """Work repeated for as long as the service runs.

    It runs on the thread of the scheduler, one job after another, so a long one
    holds up the rest. The scheduler looks once a minute, and a restart starts
    every interval again. `run` opens its own `db.database.standalone_session()`:
    a connection of the web server belongs to another loop.
    """

    name: str
    every_seconds: int
    run: Callable[[], Awaitable[None]]


@dataclass(frozen=True)
class Extension:
    name: str
    module: ModuleType
    tables: tuple[Table, ...]

    @property
    def migrations(self) -> Path | None:
        folder = Path(str(self.module.__file__)).parent / "migrations"
        return folder if folder.is_dir() else None

    @property
    def version_table(self) -> str:
        return f"alembic_version_{self.name.replace('.', '_')}"

    @property
    def jobs(self) -> tuple[Job, ...]:
        return tuple(getattr(self.module, "jobs", ()))


@lru_cache(maxsize=1)
def load() -> tuple[Extension, ...]:
    """Import the packages `EXTENSIONS` names, in that order."""
    found = []
    for name in (part.strip() for part in os.getenv("EXTENSIONS", "").split(",")):
        if not name:
            continue
        before = set(Base.metadata.tables)
        module = import_module(name)
        added = [t for key, t in Base.metadata.tables.items() if key not in before]
        extension = Extension(name, module, tuple(added))
        # Said at the start, and not by a scheduler that stops an hour later.
        if not all(isinstance(job, Job) for job in extension.jobs):
            raise TypeError(f"{name}.jobs has to be a sequence of Job")
        found.append(extension)
    return tuple(found)


def own_tables() -> list[Table]:
    """The tables of the application itself, whatever is installed next to it."""
    added = {table.name for extension in load() for table in extension.tables}
    return [table for table in Base.metadata.sorted_tables if table.name not in added]


def register(app: FastAPI) -> None:
    """Mount what every extension brings."""
    for extension in load():
        extension.module.register(app)


def answers(question: str) -> bool:
    """Whether an extension takes this decision."""
    return any(getattr(extension.module, question, None) for extension in load())


async def agree(question: str, *given: Any) -> bool:
    """Ask every extension that takes this decision. Only a plain `True` of each is a yes."""
    for extension in load():
        decide = getattr(extension.module, question, None)
        if decide is None:
            continue
        try:
            if await decide(*given) is not True:
                return False
        except Exception as exc:  # noqa: BLE001 - who cannot answer has not agreed
            _log(extension.name, question, exc)
            return False
    return True


def _account(user: db.models.User) -> Account:
    return Account(id=user.id, email=user.email, role=user.role, language=user.language)


def _note(session: AsyncSession, event: str, row: object, told: Account | Agency) -> None:
    if load():
        session.info.setdefault(_NOTES, []).append((event, row, told))


def note_new_account(session: AsyncSession, user: db.models.User) -> None:
    """Remember an account that is not committed yet."""
    _note(session, _CREATED, user, _account(user))


def note_deleted_account(session: AsyncSession, user: db.models.User) -> None:
    """Remember a deletion that is not committed yet."""
    _note(session, "account_deleted", user, _account(user))


def note_closed_agency(session: AsyncSession, agency: db.models.Agency) -> None:
    """Remember a closing that is not committed yet."""
    _note(session, "agency_closed", agency, Agency(id=agency.id))


def tell(session: AsyncSession) -> None:
    """Tell the extensions, in the background, what was just committed."""
    if not load():
        return
    # A deletion that was rolled back and done again is noted twice.
    for event, row, told in dict.fromkeys(session.info.pop(_NOTES, [])):
        # A rollback puts a new row out of its session, and a deleted one back.
        if (row in session) is not (event == _CREATED):
            continue
        for extension in load():
            handler = getattr(extension.module, event, None)
            if handler is None:
                continue
            # A task each: one that hangs does not hold up the next.
            task = asyncio.create_task(_tell(extension.name, event, handler, told))
            being_told.add(task)
            task.add_done_callback(being_told.discard)


async def _tell(
    name: str, event: str, handler: Callable[[Any], Awaitable[None]], told: Account | Agency
) -> None:
    try:
        async with asyncio.timeout(EVENT_TIMEOUT_SECONDS):
            await handler(told)
    except Exception as exc:  # noqa: BLE001 - it is committed, whatever happens here
        _log(name, event, exc)


async def may_mail(address: str) -> bool:
    """False when an extension says this address is not written to. One that cannot answer does not stop mail."""
    for extension in load():
        decide = getattr(extension.module, "may_mail", None)
        if decide is None:
            continue
        try:
            if await decide(address) is False:
                return False
        except Exception as exc:  # noqa: BLE001 - a sign-in letter matters more than the list
            _log(extension.name, "may_mail", exc)
    return True


async def mail_failed(subject: str) -> None:
    """A letter could not be sent. Said to whoever wants to hear it; the sender does not depend on it."""
    for extension in load():
        handler = getattr(extension.module, "mail_failed", None)
        if handler is None:
            continue
        try:
            async with asyncio.timeout(EVENT_TIMEOUT_SECONDS):
                await handler(subject)
        except Exception as exc:  # noqa: BLE001 - the letter is lost already
            _log(extension.name, "mail_failed", exc)


def validate_startup() -> list[str]:
    """Name the settings an extension needs and does not find, before a customer finds out."""
    missing = [
        name
        for extension in load()
        for name in getattr(extension.module, "required_settings", ())
        if not os.getenv(name, "").strip()
    ]
    if missing:
        logger.error("Settings that are empty: %s", ", ".join(missing))
    return missing


def _log(name: str, part: str, exc: Exception) -> None:
    # Not the message: a database error repeats the values, the address among them.
    logger.error("Extension %s failed in %s: %s", sanitize_for_log(name), part, type(exc).__name__)
