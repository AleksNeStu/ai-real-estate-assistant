"""The public capture endpoints: a visitor interaction and a visitor lead."""

import asyncio
import logging
from typing import Any, Optional

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_user_optional
from core.security_utils import sanitize_for_log
from db.database import get_db
from db.models import User
from db.schemas import LeadCreate, LeadResponse, TrackInteractionRequest
from notifications.lead_alerts import lead_alert_recipient, send_lead_alert

from ._router import _VISITOR_LIMIT, router
from .privacy import _capture_merge_keys, _redact_lead_identity

logger = logging.getLogger("api.routers.leads")


@router.post(
    "/track",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Track visitor interaction",
    description="Record a visitor interaction for lead scoring. Uses visitor_id cookie.",
)
async def track_interaction(
    body: TrackInteractionRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> None:
    """Track a visitor interaction."""
    from . import LeadTrackingService

    tracking_service = LeadTrackingService(session)

    # Get optional user ID if logged in
    user_id = user.id if user else None

    await tracking_service.track_interaction(
        visitor_id=body.visitor_id,
        interaction_type=body.interaction_type,
        property_id=body.property_id,
        search_query=body.search_query,
        metadata=body.metadata,
        session_id=body.session_id,
        page_url=body.page_url,
        referrer=body.referrer,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        time_spent_seconds=body.time_spent_seconds,
        user_id=user_id,
        locale=body.locale,
    )


async def _notify_operator_of_new_lead(lead: Any, request: Request) -> None:
    """Tell the operator that a capture arrived (TaskMaster #108).

    Best-effort on purpose. The row is already written, and a mail failure
    must not turn a successful capture into an error - the waitlist form would
    show its error state to a visitor whose address was in fact saved. The
    send runs in a worker thread: ``EmailService.send_email`` is synchronous
    and retries with a backoff, which would otherwise hold the event loop.
    """
    if not getattr(request.app.state, "email_enabled", False):
        # No real transport: the dummy service would swallow the send.
        return

    email_service = getattr(request.app.state, "email_service", None)
    recipient = lead_alert_recipient()
    if email_service is None or not recipient:
        return

    try:
        await asyncio.to_thread(send_lead_alert, lead, email_service, recipient)
    except Exception as exc:  # noqa: BLE001 - a mail failure is not a capture failure
        logger.warning("Lead alert not sent: %s", sanitize_for_log(exc))


@router.post(
    "/visitor",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or get visitor",
    description="Create a new visitor record or get existing one by visitor_id.",
)
async def get_or_create_visitor(
    body: LeadCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
    _limit: None = Depends(_VISITOR_LIMIT),
) -> LeadResponse:
    """Get or create a visitor lead record."""
    from . import LeadTrackingService

    tracking_service = LeadTrackingService(session)
    linked_user_id, merge_by_user, merge_by_email = _capture_merge_keys(
        user, body.user_id, body.email
    )
    lead, is_new = await tracking_service.get_or_create_visitor(
        visitor_id=body.visitor_id,
        user_id=linked_user_id,
        email=body.email,
        source=body.source,
        consent_given=body.consent_given,
        allow_user_merge=merge_by_user,
        allow_email_merge=merge_by_email,
    )

    # A capture that nobody is told about is a capture that did not happen
    # (TaskMaster #108). The operator hears about it once, here.
    if is_new and lead.email:
        await _notify_operator_of_new_lead(lead, request)

    # The contact fields are redacted: this endpoint is public, so the caller
    # may not own the lead that was found by visitor_id.
    visible_email, visible_phone, visible_name = _redact_lead_identity(lead, keep_email=body.email)
    response = LeadResponse.model_validate(lead)
    response.email = visible_email
    response.phone = visible_phone
    response.name = visible_name
    return response
