"""The people of an office, each at a browser of their own."""

from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import APIRouter, FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_active_user
from api.middleware.rate_limit import reset_route_limits
from db.database import get_db
from db.models import User

PEOPLE = {"anna": "agent", "ben": "agent", "carl": "user", "olga": "admin"}


class Site(AsyncClient):
    """The site, as whoever is named sees it."""

    people: dict[str, User]
    person: Optional[str] = None

    async def as_(self, person: Optional[str], method: str, path: str, **request):
        self.person = person
        return await self.request(method, path, **request)


@asynccontextmanager
async def open_site(session, routers: Iterable[APIRouter]) -> AsyncIterator[Site]:
    """The routes on the test's database, with an account for everybody in PEOPLE."""
    reset_route_limits()
    app = FastAPI()
    for router in routers:
        app.include_router(router)
    site = Site(transport=ASGITransport(app=app), base_url="http://test")
    site.people = {
        name: User(id=name, email=f"{name}@example.com", full_name=name.title(), role=role)
        for name, role in PEOPLE.items()
    }
    session.add_all(site.people.values())
    await session.flush()

    def signed_in() -> User:
        if site.person is None:
            raise HTTPException(status_code=401)
        return site.people[site.person]

    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_active_user] = signed_in
    async with site:
        yield site
    reset_route_limits()
