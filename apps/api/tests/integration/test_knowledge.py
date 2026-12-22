"""Everybody asks their own documents, and only those."""

import types
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update

from api.dependencies import get_rag_qa_llm_details
from api.deps.auth import get_current_user_optional
from api.routers import rag
from db.database import get_db
from db.models import KnowledgeChunk, User
from services import knowledge
from utils.response_cache import CacheConfig, ResponseCache

pytestmark = pytest.mark.asyncio


class People:
    """Browsers at one deployment. Each keeps its own cookies."""

    def __init__(self, app, users):
        self.app, self.users, self.open = app, users, []

    def browser(self, person: str | None = None) -> "Browser":
        browser = Browser(self, person)
        self.open.append(browser)
        return browser


class Browser(AsyncClient):
    def __init__(self, people: People, person: str | None):
        super().__init__(transport=ASGITransport(app=people.app), base_url="http://test")
        self.people, self.person = people, person

    async def _as_me(self, path: str, **request):
        self.people.app.dependency_overrides[get_current_user_optional] = lambda: (
            self.people.users.get(self.person)
        )
        response = await self.post(path, **request)
        assert response.status_code == 200, response.text
        return response.json()

    async def keep(self, text: str, name: str = "note.txt"):
        return await self._as_me(
            "/rag/upload", files={"files": (name, text.encode(), "text/plain")}
        )

    async def ask(self, question: str) -> str:
        return str((await self._as_me("/rag/qa", json={"question": question}))["answer"])

    async def reset(self) -> dict:
        return dict(await self._as_me("/rag/reset"))


@pytest.fixture
async def people(db_session):
    users = {name: User(id=name, email=f"{name}@example.com") for name in ("anna", "ben")}
    db_session.add_all(users.values())
    await db_session.flush()
    app = FastAPI()
    app.include_router(rag.router)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_rag_qa_llm_details] = lambda: (None, None, None)
    people = People(app, users)
    yield people
    for browser in people.open:
        await browser.aclose()


async def test_an_account_reads_its_own_documents_on_any_device(people):
    await people.browser("anna").keep("The deposit is 5000 zloty.")

    assert "5000" in await people.browser("anna").ask("How much is the deposit?")
    assert await people.browser("ben").ask("How much is the deposit?") == ""
    assert await people.browser().ask("How much is the deposit?") == ""


async def test_a_visitor_reads_only_what_their_browser_brought(people):
    one, other = people.browser(), people.browser()
    await one.keep("The deposit is 5000 zloty.")
    await other.keep("The deposit is 9000 zloty.")

    assert "5000" in await one.ask("deposit?")
    answer = await other.ask("deposit?")
    assert "9000" in answer and "5000" not in answer


async def test_a_reset_deletes_only_the_documents_of_the_caller(people):
    anna, ben = people.browser("anna"), people.browser("ben")
    await anna.keep("The deposit is 5000 zloty.")
    await ben.keep("The deposit is 9000 zloty.")

    assert (await anna.reset())["documents_remaining"] == 0

    assert await anna.ask("deposit?") == ""
    assert "9000" in await ben.ask("deposit?")


async def test_a_cached_answer_is_not_told_to_somebody_else_or_after_a_change(people):
    people.app.state.response_cache = ResponseCache(CacheConfig(enabled=True, ttl_seconds=600))
    anna = people.browser("anna")
    await anna.keep("The deposit is 5000 zloty.")
    await anna.ask("deposit?")

    assert await people.browser("ben").ask("deposit?") == ""
    await anna.reset()
    assert await anna.ask("deposit?") == ""


async def test_the_documents_of_a_visitor_go_after_a_day(people, db_session):
    visitor, anna = people.browser(), people.browser("anna")
    await visitor.keep("The deposit is 5000 zloty.")
    await anna.keep("The deposit is 9000 zloty.")
    long_ago = datetime.now(UTC) - timedelta(hours=25)
    await db_session.execute(update(KnowledgeChunk).values(created_at=long_ago))

    assert await visitor.ask("deposit?") == ""
    await people.browser().keep("Something else entirely.")

    left = (await db_session.execute(select(KnowledgeChunk.user_id))).scalars().all()
    assert sorted(left, key=str) == [None, "anna"], "an account keeps its documents"


async def test_the_cookie_of_a_visitor_is_not_in_the_database(people, db_session):
    visitor = people.browser()
    await visitor.keep("The deposit is 5000 zloty.")

    cookie = visitor.cookies[knowledge.VISITOR_COOKIE]
    assert await db_session.scalar(select(KnowledgeChunk.visitor)) != cookie


async def test_nobody_keeps_more_than_there_is_room_for(people, db_session, monkeypatch):
    monkeypatch.setattr(knowledge, "MAX_CHUNKS", 1)
    anna = people.browser("anna")
    await anna.keep("The first document.")

    response = await anna.post(
        "/rag/upload", files={"files": ("b.txt", b"The second document.", "text/plain")}
    )

    assert response.status_code == 422
    assert "no room" in response.text
    assert await db_session.scalar(select(func.count()).select_from(KnowledgeChunk)) == 1


async def test_an_answer_names_the_page_it_comes_from(people, monkeypatch):
    pages = [
        types.SimpleNamespace(extract_text=lambda text=text: text) for text in ("alpha", "beta")
    ]
    reader = types.SimpleNamespace(PdfReader=lambda _stream: types.SimpleNamespace(pages=pages))
    monkeypatch.setitem(__import__("sys").modules, "pypdf", reader)
    anna = people.browser("anna")

    await anna._as_me("/rag/upload", files={"files": ("doc.pdf", b"%PDF-", "application/pdf")})
    answer = await anna._as_me("/rag/qa", json={"question": "beta"})

    assert [citation["page_number"] for citation in answer["citations"]] == [2]
