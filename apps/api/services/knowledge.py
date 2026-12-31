"""The documents a person asks questions about. Nobody else can.

Every chunk of text has an owner: an account, or the browser of a visitor
without one. A visitor's documents are deleted after a day.
"""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Any, Iterable, Optional

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from db.models import KnowledgeChunk
from utils.response_cache import tenant_key

# The cookie that recognises the browser of a visitor.
VISITOR_COOKIE = "knowledge_visitor"
VISITOR_KEEPS = timedelta(hours=24)

# About five megabytes of text. A question reads all of it.
MAX_CHUNKS = 5_000


class KnowledgeFull(Exception):
    """The owner has reached the number of chunks one person may keep."""


class KnowledgeStore:
    """The documents of one owner."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        user_id: Optional[str] = None,
        visitor: Optional[str] = None,
    ):
        self.session = session
        self.user_id = user_id
        self.visitor = hashlib.sha256(visitor.encode()).hexdigest() if visitor else None

    @property
    def has_owner(self) -> bool:
        return bool(self.user_id or self.visitor)

    def _mine(self) -> Any:
        if self.user_id:
            return KnowledgeChunk.user_id == self.user_id
        fresh = KnowledgeChunk.created_at > datetime.now(UTC) - VISITOR_KEEPS
        return (KnowledgeChunk.visitor == (self.visitor or "")) & fresh

    async def add(self, source: str, segments: Iterable[tuple[str, dict[str, Any]]]) -> int:
        """Keep a document. Returns the number of chunks it became."""
        if not self.has_owner:
            raise ValueError("A document needs an owner")
        settings = get_settings()
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
        )
        pieces = [
            (chunk, details) for text, details in segments for chunk in splitter.split_text(text)
        ]
        if await self.count() + len(pieces) > MAX_CHUNKS:
            raise KnowledgeFull("There is no room for this document. Remove the others first.")
        self.session.add_all(
            KnowledgeChunk(
                user_id=self.user_id,
                visitor=None if self.user_id else self.visitor,
                source=source,
                position=position,
                text=text,
                details=details,
            )
            for position, (text, details) in enumerate(pieces)
        )
        await self.session.flush()
        return len(pieces)

    async def search(self, question: str, k: int = 5) -> list[tuple[Document, float]]:
        """The chunks that share the most words with the question."""
        words = set(re.findall(r"\w{3,}", question.lower())) or set(question.lower().split())
        query = select(KnowledgeChunk).where(self._mine()).order_by(KnowledgeChunk.created_at)
        found = []
        for chunk in (await self.session.execute(query)).scalars():
            text = chunk.text.lower()
            if score := sum(word in text for word in words):
                about = {"source": chunk.source, "chunk_index": chunk.position, **chunk.details}
                found.append((Document(page_content=chunk.text, metadata=about), float(score)))
        found.sort(key=lambda match: match[1], reverse=True)
        return found[:k]

    async def count(self) -> int:
        query = select(func.count()).select_from(KnowledgeChunk).where(self._mine())
        return await self.session.scalar(query) or 0

    async def revision(self) -> str:
        """Changes whenever the documents of the owner do."""
        query = select(func.count(), func.max(KnowledgeChunk.created_at)).where(self._mine())
        count, latest = (await self.session.execute(query)).one()
        return tenant_key(str(self.user_id or self.visitor), count, latest)

    async def clear(self) -> int:
        """Delete the documents of the owner. Returns how many chunks went."""
        removed = await self.count()
        await self.session.execute(
            delete(KnowledgeChunk).where(self._mine()),
            execution_options={"synchronize_session": False},
        )
        return removed


async def forget_old_visitors(session: AsyncSession) -> None:
    """Delete what visitors left more than a day ago."""
    old = KnowledgeChunk.created_at <= datetime.now(UTC) - VISITOR_KEEPS
    await session.execute(
        delete(KnowledgeChunk).where(KnowledgeChunk.visitor.is_not(None), old),
        execution_options={"synchronize_session": False},
    )
