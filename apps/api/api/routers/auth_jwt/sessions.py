"""Where an account is signed in, and how to end it."""

from datetime import UTC, datetime
from typing import Optional

from fastapi import Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_active_user
from api.routers.leads.privacy import _is_demo_actor
from core.jwt import get_access_token_expire_minutes
from db.database import get_db
from db.models import RefreshToken, User
from db.repositories import RefreshTokenRepository

from .routes import router
from .security import _clear_auth_cookies


class OpenSession(BaseModel):
    """One browser or app the account is signed in with."""

    id: str
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    last_active_at: datetime
    current: bool


class OpenSessions(BaseModel):
    sessions: list[OpenSession]
    # A session that was ended keeps the access it already holds for this long.
    ends_within_minutes: int


async def _own_account(user: User = Depends(get_current_active_user)) -> User:
    """The shared demo account belongs to nobody, so nobody reads its sessions."""
    if _is_demo_actor(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The demo account has no sessions.")
    return user


async def _current(
    refresh_token: Optional[str] = Cookie(default=None, alias="refresh_token"),
    session: AsyncSession = Depends(get_db),
) -> Optional[RefreshToken]:
    """The session this request comes from."""
    if not refresh_token:
        return None
    return await RefreshTokenRepository(session).get_by_token(refresh_token)


@router.get("/sessions", response_model=OpenSessions, summary="List where I am signed in")
async def list_sessions(
    user: User = Depends(_own_account),
    current: Optional[RefreshToken] = Depends(_current),
    session: AsyncSession = Depends(get_db),
) -> OpenSessions:
    """Every open session of the account, the latest first."""
    rows = await RefreshTokenRepository(session).list_open(user.id)
    return OpenSessions(
        sessions=[
            OpenSession(
                id=row.id,
                user_agent=row.user_agent,
                ip_address=row.ip_address,
                # SQLite keeps no zone; a browser would read the time as its own.
                last_active_at=row.created_at.replace(tzinfo=row.created_at.tzinfo or UTC),
                current=current is not None and row.id == current.id,
            )
            for row in rows
        ],
        ends_within_minutes=get_access_token_expire_minutes(),
    )


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="End one session",
)
async def end_session(
    session_id: str,
    response: Response,
    user: User = Depends(_own_account),
    current: Optional[RefreshToken] = Depends(_current),
    session: AsyncSession = Depends(get_db),
) -> None:
    repo = RefreshTokenRepository(session)
    row = next((row for row in await repo.list_open(user.id) if row.id == session_id), None)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This session is not open.")
    await repo.revoke(row)
    if current is not None and current.id == row.id:
        _clear_auth_cookies(response)


@router.delete(
    "/sessions",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="End every session but this one",
)
async def end_other_sessions(
    user: User = Depends(_own_account),
    current: Optional[RefreshToken] = Depends(_current),
    session: AsyncSession = Depends(get_db),
) -> None:
    await RefreshTokenRepository(session).revoke_all_for_user(
        user.id, keep=current.id if current else None
    )
