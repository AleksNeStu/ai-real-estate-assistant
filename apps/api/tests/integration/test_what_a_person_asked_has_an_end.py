"""What a person wrote to the assistant is theirs to take and to delete, and it ends by itself."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import HumanMessage
from sqlalchemy import func, select

from agents import classification_metrics
from agents.classification_metrics import ClassificationMetrics, log_classification_metrics
from agents.query_analyzer import Complexity, QueryAnalysis, QueryIntent
from ai import context_metrics, memory
from api.deps.auth import get_current_active_user
from api.routers import profile
from config.settings import AppSettings, settings
from db.database import get_db
from db.models import RankingConfig, SearchEvent, SearchFeedback, User
from notifications.scheduler import NotificationScheduler
from services import chat_history
from utils.auth_storage import AuthStorage

NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The files of the assistant, in a place of their own."""
    monkeypatch.setattr(memory, "DB_PATH", tmp_path / "sessions.db")
    monkeypatch.setattr(memory, "CONNECTION_STRING", f"sqlite:///{tmp_path / 'sessions.db'}")
    monkeypatch.setattr(classification_metrics, "METRICS_DB_PATH", tmp_path / "queries.db")
    monkeypatch.setattr(context_metrics, "CONTEXT_METRICS_DB_PATH", tmp_path / "context.db")
    monkeypatch.setattr(settings, "auth_storage_dir", str(tmp_path / "auth"))
    return tmp_path


def _asked(text: str, session_id: str | None, when: datetime = NOW) -> None:
    """The line the analysis of a question leaves behind."""
    classification_metrics.init_metrics_db(classification_metrics.METRICS_DB_PATH)
    log_classification_metrics(
        ClassificationMetrics(
            timestamp=when.astimezone().replace(tzinfo=None),
            session_id=session_id,
            query=text,
            query_length=len(text),
            primary_intent=QueryIntent.SIMPLE_RETRIEVAL,
            secondary_intents=[],
            confidence=0.9,
            complexity=Complexity.SIMPLE,
            processing_time_ms=1,
            route_taken="rag",
            tools_used=[],
            user_feedback=None,
            language_detected="en",
            ambiguity_signals=[],
        ),
        classification_metrics.METRICS_DB_PATH,
    )


def _talk(session_id: str, user_id: str | None, text: str, when: datetime = NOW) -> str:
    used = chat_history.open_session(session_id, user_id, now=when)
    memory.get_session_history(used).add_message(HumanMessage(content=text))
    _asked(text, used, when)
    return used


def _left() -> str:
    """Every byte of the files, so a deleted text is seen even in a free page."""
    paths = (memory.DB_PATH, classification_metrics.METRICS_DB_PATH)
    return "".join(path.read_bytes().decode("latin-1") for path in paths)


@pytest.fixture
async def anna(db_session):
    user = User(id="anna", email="anna@example.com", full_name="Anna")
    ben = User(id="ben", email="ben@example.com", full_name="Ben")
    db_session.add_all([user, ben])
    await db_session.commit()
    return user


@pytest.fixture
async def client(db_session, anna):
    app = FastAPI()
    app.include_router(profile.router)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_active_user] = lambda: anna
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _delete(client: AsyncClient) -> None:
    response = await client.request("DELETE", "/profile", json={"email": "anna@example.com"})
    assert response.status_code == 204, response.text


@pytest.mark.asyncio
async def test_the_export_holds_the_conversations_of_the_account(client):
    _talk("s-anna", "anna", "a flat near my mother")
    _talk("s-ben", "ben", "what ben wants")
    _talk("s-visitor", None, "what a visitor wants")

    data = (await client.get("/profile/export")).json()

    assert [chat["session_id"] for chat in data["chat_sessions"]] == ["s-anna"]
    assert data["chat_sessions"][0]["messages"] == [
        {"type": "human", "content": "a flat near my mother"}
    ]
    assert "what ben" not in json.dumps(data) and "a visitor" not in json.dumps(data)


@pytest.mark.asyncio
async def test_an_account_without_a_conversation_exports_none(client):
    assert "chat_sessions" not in (await client.get("/profile/export")).json()


@pytest.mark.asyncio
async def test_deleting_the_account_deletes_what_it_asked(client):
    _talk("s-anna", "anna", "a flat near my mother")
    _talk("s-ben", "ben", "what ben wants")

    await _delete(client)

    assert "near my mother" not in _left()
    assert _left().count("what ben wants") == 2


@pytest.mark.asyncio
async def test_deleting_the_account_deletes_the_searches_it_rated(client, db_session):
    config = RankingConfig(name="default")
    db_session.add(config)
    await db_session.flush()
    for name in ("anna", "ben"):
        db_session.add_all(
            [
                SearchFeedback(search_query=name, property_id="p", rating=5, user_id=name),
                SearchEvent(
                    session_id=name,
                    user_id=name,
                    ranking_config_id=config.id,
                    query=name,
                    results_count=0,
                    processing_time_ms=1,
                ),
            ]
        )
    await db_session.commit()

    await _delete(client)

    assert (await db_session.scalars(select(SearchFeedback.search_query))).all() == ["ben"]
    assert await db_session.scalar(select(func.count()).select_from(SearchEvent)) == 1


@pytest.mark.asyncio
async def test_deleting_the_account_deletes_its_codes_and_sessions_by_e_mail(client):
    codes = AuthStorage(settings.auth_storage_dir)
    codes.set_code("anna@example.com", "123456", 10)
    codes.create_session("anna@example.com", 30)
    kept = codes.create_session("ben@example.com", 30)

    await _delete(client)

    after = AuthStorage(settings.auth_storage_dir)
    assert after.get_session(kept) is not None
    assert "anna" not in after.codes_file.read_text() + after.sessions_file.read_text()


def test_a_visitor_who_signs_in_takes_the_conversation_along():
    _talk("s-1", None, "asked before the sign-in")
    _talk("s-1", "anna", "asked after it")
    # The session of the browser runs out in the middle: the conversation is still hers.
    _talk("s-1", None, "asked later")

    (chat,) = chat_history.conversations_of("anna")
    assert len(chat["messages"]) == 3


def test_another_account_does_not_continue_the_conversation():
    _talk("s-1", "anna", "a flat near my mother")

    used = _talk("s-1", "ben", "what ben wants")

    assert used != "s-1"
    assert "ben wants" not in json.dumps(chat_history.conversations_of("anna"))
    assert "my mother" not in json.dumps(chat_history.conversations_of("ben"))


def test_what_is_older_than_the_limit_is_deleted():
    _talk("old", None, "an old question", NOW - timedelta(days=31))
    _talk("old-anna", "anna", "an old question of anna", NOW - timedelta(days=31))
    _talk("alive", "anna", "asked in november", NOW - timedelta(days=31))
    chat_history.open_session("alive", "anna", now=NOW - timedelta(days=1))
    _talk("new", None, "a new question", NOW - timedelta(days=29))
    _asked("nobody knows whose", None, NOW - timedelta(days=31))

    chat_history.purge(30, now=NOW)

    left = _left()
    assert "an old question" not in left
    assert "nobody knows whose" not in left
    assert "a new question" in left
    # A conversation ends that long after its last message.
    assert len(chat_history.conversations_of("anna")) == 1


def test_a_conversation_from_before_the_limit_existed_ends_too():
    """Nothing says when it was held, so its time starts with the first purge."""
    memory.get_session_history("legacy").add_message(HumanMessage(content="held long ago"))

    chat_history.purge(30, now=NOW)
    assert "held long ago" in _left_messages()
    chat_history.purge(30, now=NOW + timedelta(days=31))
    assert "held long ago" not in _left_messages()


def _left_messages() -> str:
    with sqlite3.connect(memory.DB_PATH) as connection:
        return str(connection.execute("SELECT message FROM message_store").fetchall())


def test_a_purge_of_nothing_is_no_error():
    assert chat_history.purge(30, now=NOW) == 0
    assert chat_history.conversations_of("anna") == []
    chat_history.forget("anna")


@pytest.fixture
def scheduler() -> NotificationScheduler:
    return NotificationScheduler(MagicMock(), storage_path_alerts=".test_alerts")


def test_the_scheduler_purges_once_an_hour(scheduler, monkeypatch):
    days: list[int] = []
    monkeypatch.setattr(chat_history, "purge", lambda limit: days.append(limit) or 2)
    monkeypatch.setattr(settings, "chat_retention_days", 14)

    assert scheduler._run_chat_purge(NOW) == {"purged": 2}
    assert scheduler._run_chat_purge(NOW + timedelta(minutes=59))["purged"] == 0
    assert scheduler._run_chat_purge(NOW + timedelta(minutes=61)) == {"purged": 2}
    assert days == [14, 14]


def test_the_scheduler_runs_the_purge(scheduler, monkeypatch):
    monkeypatch.setattr(scheduler, "_run_chat_purge", lambda now: {"purged": 3})
    for job in ("_run_search_alerts", "_run_price_snapshot_capture", "_run_anomaly_detection"):
        monkeypatch.setattr(scheduler, job, lambda now: {})
    monkeypatch.setattr(scheduler, "_run_buyer_memory_purge", lambda now: {})
    assert scheduler.run_pending(NOW)["stats"]["chats_purged"] == 3


def test_zero_days_keep_everything(scheduler, monkeypatch):
    monkeypatch.setattr(settings, "chat_retention_days", 0)
    monkeypatch.setattr(chat_history, "purge", MagicMock(side_effect=AssertionError))
    assert scheduler._run_chat_purge(NOW)["purged"] == 0


def test_the_limit_is_thirty_days_unless_the_deployment_says_otherwise(monkeypatch):
    monkeypatch.delenv("CHAT_RETENTION_DAYS")
    assert AppSettings().chat_retention_days == 30


def test_a_purge_that_fails_is_tried_again(scheduler, monkeypatch):
    monkeypatch.setattr(settings, "chat_retention_days", 30)
    monkeypatch.setattr(chat_history, "purge", MagicMock(side_effect=sqlite3.OperationalError))
    assert "error" in scheduler._run_chat_purge(NOW)
    monkeypatch.setattr(chat_history, "purge", lambda limit: 1)
    assert scheduler._run_chat_purge(NOW + timedelta(minutes=1)) == {"purged": 1}


def test_a_stored_question_names_its_conversation(monkeypatch):
    """Without it the question of an account cannot be found when the account goes."""
    from agents.hybrid_agent import routing

    stored: list[ClassificationMetrics] = []
    monkeypatch.setattr(routing, "log_classification_metrics", stored.append)
    agent = MagicMock()
    agent.memory.chat_memory = memory.get_session_history("s-anna")

    routing.HybridRoutingMixin._log_metrics(
        agent,
        analysis=QueryAnalysis(
            query="a flat",
            intent=QueryIntent.SIMPLE_RETRIEVAL,
            complexity=Complexity.SIMPLE,
            confidence=0.9,
        ),
        session_id=None,
        query="a flat",
        processing_time_ms=1,
        route_taken="rag",
    )
    assert stored[0].session_id == "s-anna"


def test_a_chat_turn_is_kept_for_the_person_who_is_signed_in(monkeypatch):
    from api.routers import chat

    monkeypatch.setattr(chat, "create_hybrid_agent", MagicMock())
    request = MagicMock(message="a flat near my mother", session_id="s-1")
    chat._build_agent_and_process(request, MagicMock(), MagicMock(), MagicMock(), "anna")
    with sqlite3.connect(memory.DB_PATH) as connection:
        owners = connection.execute("SELECT session_id, user_id FROM chat_sessions").fetchall()
    assert owners == [("s-1", "anna")]
