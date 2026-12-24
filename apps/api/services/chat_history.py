"""The conversations with the assistant: whose they are, and when they end.

The messages lie in a file of their own (`ai/memory.py`), next to the questions the
analysis of a query stored (`agents/classification_metrics.py`) and the token counts of
a conversation (`ai/context_metrics.py`). None of them knows an account or an end. The
table `chat_sessions` here says both: whose a conversation is, and when it was last used.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from agents import classification_metrics
from ai import context_metrics, memory

# The rows of some conversations, by their ids.
_BY_SESSION = "session_id IN (SELECT value FROM json_each(?))"


@contextmanager
def _open(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    try:
        # A deleted text is overwritten, not only unlinked from its table.
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA secure_delete = ON")
        with connection:
            yield connection
    finally:
        connection.close()


@contextmanager
def _chats() -> Iterator[sqlite3.Connection]:
    with _open(memory.DB_PATH) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS chat_sessions "
            "(session_id TEXT PRIMARY KEY, user_id TEXT, last_used TEXT NOT NULL)"
        )
        # The table of the messages, as the library creates it with the first one.
        connection.execute(
            "CREATE TABLE IF NOT EXISTS message_store "
            "(id INTEGER NOT NULL PRIMARY KEY, session_id TEXT, message TEXT)"
        )
        yield connection


def open_session(session_id: str, user_id: str | None, now: datetime | None = None) -> str:
    """Note that the conversation is used, and by whom. Returns the id to go on with.

    A visitor who signs in takes the conversation along. Another account does not
    continue it: they get one of their own.
    """
    used = (now or datetime.now(UTC)).isoformat()
    with _chats() as connection:
        known = connection.execute(
            "SELECT user_id FROM chat_sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        if known and known[0] and user_id and known[0] != user_id:
            session_id = str(uuid4())
        connection.execute(
            "INSERT INTO chat_sessions (session_id, user_id, last_used) VALUES (?, ?, ?) "
            "ON CONFLICT (session_id) DO UPDATE SET "
            "user_id = coalesce(user_id, excluded.user_id), last_used = excluded.last_used",
            (session_id, user_id, used),
        )
    return session_id


def conversations_of(user_id: str) -> list[dict[str, Any]]:
    """The conversations of an account, for its export."""
    with _chats() as connection:
        sessions = connection.execute(
            "SELECT session_id, last_used FROM chat_sessions WHERE user_id = ? ORDER BY last_used",
            (user_id,),
        ).fetchall()
        return [
            {
                "session_id": session_id,
                "last_used": last_used,
                "messages": [
                    _told(json.loads(message))
                    for (message,) in connection.execute(
                        "SELECT message FROM message_store WHERE session_id = ? ORDER BY id",
                        (session_id,),
                    )
                ],
            }
            for session_id, last_used in sessions
        ]


def _told(message: dict[str, Any]) -> dict[str, Any]:
    return {"type": message.get("type"), "content": message.get("data", {}).get("content")}


def forget(user_id: str) -> None:
    """Delete the conversations of an account and the questions stored from them."""
    with _chats() as connection:
        rows = connection.execute(
            "SELECT session_id FROM chat_sessions WHERE user_id = ?", (user_id,)
        ).fetchall()
    _delete([session_id for (session_id,) in rows])


def purge(days: int, now: datetime | None = None) -> int:
    """Delete what was last used more than so many days ago, whoever it belongs to."""
    now = now or datetime.now(UTC)
    limit = now - timedelta(days=days)
    with _chats() as connection:
        # A conversation from before this table has no date: its time starts now.
        connection.execute(
            "INSERT OR IGNORE INTO chat_sessions (session_id, last_used) "
            "SELECT DISTINCT session_id, ? FROM message_store WHERE session_id IS NOT NULL",
            (now.isoformat(),),
        )
        rows = connection.execute(
            "SELECT session_id FROM chat_sessions WHERE last_used < ?", (limit.isoformat(),)
        ).fetchall()
    _delete([session_id for (session_id,) in rows])
    # A question also ends on its own: it may name no conversation. Its time is the
    # local one of the server, without a zone.
    local = limit.astimezone().replace(tzinfo=None).isoformat()
    questions = sum(_delete_beside("timestamp < ?", local))
    return len(rows) + questions


def _delete(sessions: list[str]) -> None:
    """The questions go first: the conversation is what leads to them."""
    ids = json.dumps(sessions)
    _delete_beside(_BY_SESSION, ids)
    with _chats() as connection:
        connection.execute(f"DELETE FROM message_store WHERE {_BY_SESSION}", (ids,))  # nosec B608
        connection.execute(f"DELETE FROM chat_sessions WHERE {_BY_SESSION}", (ids,))  # nosec B608


def _delete_beside(condition: str, value: str) -> list[int]:
    """Delete from the two files beside the messages. Returns the rows of each."""
    deleted = []
    for path, table in (
        (classification_metrics.METRICS_DB_PATH, "classification_metrics"),
        (context_metrics.CONTEXT_METRICS_DB_PATH, "context_metrics"),
    ):
        if not path.exists():
            continue
        with _open(path) as connection:
            known = connection.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,))
            if known.fetchone():
                sql = f"DELETE FROM {table} WHERE {condition}"  # nosec B608 - our own words
                deleted.append(connection.execute(sql, (value,)).rowcount)
    return deleted
