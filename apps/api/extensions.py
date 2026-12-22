"""Packages a distribution adds to the service, without a change to its files.

`EXTENSIONS=package,other.package` names them. A package has

- `register(app)`, which mounts its routers;
- its tables on `db.database.Base`, imported when the package is imported;
- a `migrations/` folder, when it has tables. Its revisions form a chain of
  their own, kept in a version table of their own, so neither side has to know
  the other's.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from types import ModuleType

from fastapi import FastAPI
from sqlalchemy import Table

import db.models  # noqa: F401 - the application's own tables come first
from db.database import Base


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
        found.append(Extension(name, module, tuple(added)))
    return tuple(found)


def own_tables() -> list[Table]:
    """The tables of the application itself, whatever is installed next to it."""
    added = {table.name for extension in load() for table in extension.tables}
    return [table for table in Base.metadata.sorted_tables if table.name not in added]


def register(app: FastAPI) -> None:
    """Mount what every extension brings."""
    for extension in load():
        extension.module.register(app)
