"""Reading and writing the clients of one agent."""

from datetime import UTC, date, datetime
from typing import Optional, Sequence

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.text import fold
from db.models import (
    AgentInquiry,
    Client,
    ClientNote,
    Shortlist,
    ShortlistItem,
    ViewingAppointment,
)
from db.photo_repos import SHOWN

OPEN = "open"
# What a visitor sent and nobody answered yet.
UNANSWERED = ("new", "read")
REQUESTED, CONFIRMED = "requested", "confirmed"

_WITH_REQUESTS = (
    selectinload(Client.enquiries),
    selectinload(Client.viewings),
    selectinload(Client.shortlists).selectinload(Shortlist.items.and_(SHOWN)),
)


class ClientRepository:
    def __init__(self, session: AsyncSession, user_id: str):
        self.session = session
        self.user_id = user_id
        self.mine = Client.user_id == user_id

    async def count(self, *conditions: object) -> int:
        found = select(func.count(Client.id)).where(self.mine, *conditions)  # type: ignore[arg-type]
        return int(await self.session.scalar(found) or 0)

    async def add(self, client: Client) -> Client:
        client.user_id = self.user_id
        self.session.add(client)
        await self.session.flush()
        return client

    async def get(self, client_id: str) -> Optional[Client]:
        """The card with everything on it. Anybody else's is not there."""
        found: Optional[Client] = await self.session.scalar(
            select(Client)
            .where(self.mine, Client.id == client_id)
            .options(selectinload(Client.notes), *_WITH_REQUESTS)
            .execution_options(populate_existing=True)
        )
        return found

    async def find(
        self, text: str, status: Optional[str], limit: int, offset: int
    ) -> tuple[list[Client], int]:
        """The ones something happens with first. The ones that ended come last."""
        conditions = [
            Client.search_text.contains(word, autoescape=True) for word in fold(text).split()
        ]
        if status:
            conditions.append(Client.status == status)
        rows = await self.session.scalars(
            select(Client)
            .where(self.mine, *conditions)
            .order_by(Client.next_on.is_(None), Client.next_on, Client.created_at.desc(), Client.id)
            .limit(limit)
            .offset(offset)
        )
        return list(rows), await self.count(*conditions)

    async def waiting(self, day: date, start: datetime, end: datetime) -> Sequence[Client]:
        """Everybody something has to be done for on this day, which lasts from start to end."""
        asked = Client.enquiries.any(AgentInquiry.status.in_(UNANSWERED))
        seen = Client.viewings.any(
            or_(
                ViewingAppointment.status == REQUESTED,
                and_(
                    ViewingAppointment.status == CONFIRMED,
                    ViewingAppointment.confirmed_datetime >= start,
                    ViewingAppointment.confirmed_datetime < end,
                ),
            )
        )
        said_yes = (
            select(ShortlistItem.id)
            .join(Shortlist, Shortlist.id == ShortlistItem.shortlist_id)
            .where(
                Shortlist.client_id == Client.id,
                ShortlistItem.reacted_at > func.coalesce(Client.planned_at, Client.created_at),
            )
            .exists()
        )
        due = and_(Client.status == OPEN, Client.next_on <= day)
        found = await self.session.scalars(
            select(Client)
            .where(self.mine, or_(asked, seen, said_yes, due))
            .options(*_WITH_REQUESTS)
            .execution_options(populate_existing=True)
        )
        return found.all()

    async def next_day_after(self, day: date) -> Optional[date]:
        found: Optional[date] = await self.session.scalar(
            select(func.min(Client.next_on)).where(
                self.mine, Client.status == OPEN, Client.next_on > day
            )
        )
        return found

    async def note(self, client_id: str, text: str, kind: str = "note") -> ClientNote:
        note = ClientNote(user_id=self.user_id, client_id=client_id, text=text, kind=kind)
        self.session.add(note)
        await self.session.flush()
        return note

    async def delete_note(self, client_id: str, note_id: str) -> bool:
        gone = await self.session.scalar(
            delete(ClientNote)
            .where(
                ClientNote.id == note_id,
                ClientNote.client_id == client_id,
                ClientNote.user_id == self.user_id,
            )
            .returning(ClientNote.id)
        )
        return gone is not None

    async def delete(self, client_id: str) -> bool:
        """The card, its notes, and what the client sent."""
        gone = await self.session.scalar(
            delete(Client).where(self.mine, Client.id == client_id).returning(Client.id)
        )
        return gone is not None

    async def who_wrote(self, name: str, email: str, phone: Optional[str]) -> Client:
        """The card a message belongs on: the one with this address, or a new one.

        It says nothing about the client that the agent did not know: whoever sends
        a message can write any address into it. A client who comes back after it
        ended is open again. Whatever is new or open again has today as its day.
        """
        client: Optional[Client] = await self.session.scalar(
            select(Client)
            .where(self.mine, func.lower(Client.email) == email.lower())
            .order_by((Client.status == OPEN).desc(), Client.created_at.desc())
            .limit(1)
        )
        today = datetime.now(UTC).date()
        if client is None:
            return await self.add(Client(name=name, email=email, phone=phone, next_on=today))
        if client.status != OPEN:
            client.status, client.next_step, client.next_on = OPEN, None, today
            await self.session.flush()
        return client
