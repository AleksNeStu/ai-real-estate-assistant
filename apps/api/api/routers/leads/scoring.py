"""The scoring of a lead: the endpoints that score and the administration of it."""

import logging
from typing import Any, Optional

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_active_user, get_current_user_optional
from db.database import get_db
from db.models import User
from db.schemas import (
    CreateAndScoreLeadRequest,
    LeadScoreInputSchema,
    LeadWithScoreResponse,
    PrioritizedScoreResponse,
    RecalculateScoresRequest,
    RecalculateScoresResponse,
)
from services.lead_scoring import LeadScoringInput

from ._router import _LEAD_LIMIT, router
from .privacy import _capture_merge_keys, _is_demo_actor, _redact_lead_identity

logger = logging.getLogger("api.routers.leads")


@router.post(
    "",
    response_model=LeadWithScoreResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and score a lead",
    description="Create a new lead and immediately calculate its priority score "
    "based on budget fit, urgency, and engagement signals.",
)
async def create_and_score_lead(
    body: CreateAndScoreLeadRequest,
    session: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
    _limit: None = Depends(_LEAD_LIMIT),
) -> LeadWithScoreResponse:
    """Create a lead and score it in one request."""
    from . import (
        LeadRepository,
        LeadScoringService,
        LeadTrackingService,
        PrioritizedLeadScoringService,
    )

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

    # Update budget if provided
    if body.budget_min is not None or body.budget_max is not None:
        lead_repo = LeadRepository(session)
        await lead_repo.update(
            lead,
            budget_min=body.budget_min,
            budget_max=body.budget_max,
        )

    # Score using PrioritizedLeadScoringService
    scoring_svc = PrioritizedLeadScoringService(session)
    lead_input = LeadScoringInput(
        budget_min=body.budget_min,
        budget_max=body.budget_max,
        target_price_min=body.target_price_min,
        target_price_max=body.target_price_max,
        has_email=body.email is not None,
        has_phone=body.phone is not None,
        has_name=body.name is not None,
        source=body.source,
        agent_id=body.agent_id,
        property_id=body.property_id,
        desired_move_date=body.desired_move_date,
    )
    result = scoring_svc.score_lead(lead_input)

    # Also run the standard scoring if there are interactions
    std_scoring = LeadScoringService(session)
    await std_scoring.score_lead(lead.id)

    visible_email, visible_phone, visible_name = _redact_lead_identity(
        lead, keep_email=body.email, keep_name=body.name
    )

    return LeadWithScoreResponse(
        id=lead.id,
        visitor_id=lead.visitor_id,
        user_id=lead.user_id,
        email=visible_email,
        phone=visible_phone,
        name=visible_name,
        budget_min=lead.budget_min,
        budget_max=lead.budget_max,
        preferred_locations=lead.preferred_locations,
        status=lead.status,
        source=lead.source,
        current_score=lead.current_score,
        first_seen_at=lead.first_seen_at,
        last_activity_at=lead.last_activity_at,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
        consent_given=lead.consent_given,
        consent_at=lead.consent_at,
        assigned_agent_id=None,
        assigned_agent_name=None,
        latest_score=None,
        interaction_count=0,
        priority_score=PrioritizedScoreResponse(
            score=result.score,
            budget_fit=result.budget_fit,
            urgency=result.urgency,
            engagement=result.engagement,
            priority_tier=result.priority_tier,
            factors=result.factors,
            recommendations=result.recommendations,
        ),
    )


@router.post(
    "/scores",
    response_model=PrioritizedScoreResponse,
    summary="Score lead data",
    description="Calculate priority score for provided lead data without creating a record. "
    "Returns budget fit, urgency, and engagement breakdown.",
)
async def score_lead_data(
    body: LeadScoreInputSchema,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> PrioritizedScoreResponse:
    """Score lead data and return breakdown without persisting."""
    from . import PrioritizedLeadScoringService

    scoring_svc = PrioritizedLeadScoringService(session)

    lead_input = LeadScoringInput(
        budget_min=body.budget_min,
        budget_max=body.budget_max,
        target_price_min=body.target_price_min,
        target_price_max=body.target_price_max,
        searches=body.searches,
        property_views=body.property_views,
        favorites=body.favorites,
        inquiries=body.inquiries,
        contact_requests=body.contact_requests,
        desired_move_date=body.desired_move_date,
        days_since_first_seen=body.days_since_first_seen,
        days_since_last_activity=body.days_since_last_activity,
        has_email=body.has_email,
        has_phone=body.has_phone,
        has_name=body.has_name,
        source=body.source,
        agent_id=body.agent_id,
        property_id=body.property_id,
    )
    result = scoring_svc.score_lead(lead_input)

    return PrioritizedScoreResponse(
        score=result.score,
        budget_fit=result.budget_fit,
        urgency=result.urgency,
        engagement=result.engagement,
        priority_tier=result.priority_tier,
        factors=result.factors,
        recommendations=result.recommendations,
    )


@router.post(
    "/scores/recalculate",
    response_model=RecalculateScoresResponse,
    summary="Recalculate lead scores",
    description="Trigger recalculation of lead scores. Admin only.",
)
async def recalculate_scores(
    body: Optional[RecalculateScoresRequest] = None,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> RecalculateScoresResponse:
    """Recalculate lead scores."""
    if user.role not in ("admin", "superuser") or _is_demo_actor(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can recalculate scores",
        )

    import time

    from . import LeadScoringService

    start_time = time.time()

    scoring_service = LeadScoringService(session)
    result = await scoring_service.recalculate_all_scores(
        lead_ids=body.lead_ids if body else None,
        max_age_hours=24,
        force=body.force if body else False,
    )

    duration = time.time() - start_time

    return RecalculateScoresResponse(
        recalculated_count=result["recalculated"],
        failed_count=result["failed"],
        duration_seconds=duration,
        message=f"Recalculated {result['recalculated']} scores in {duration:.2f}s",
    )


@router.get(
    "/scores/statistics",
    response_model=dict[str, Any],
    summary="Get scoring statistics",
    description="Get overall lead scoring statistics.",
)
async def get_scoring_statistics(
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Get scoring statistics."""
    from . import LeadScoringService

    if user.role not in ("admin", "superuser"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can view scoring statistics",
        )

    scoring_service = LeadScoringService(session)
    return await scoring_service.get_scoring_statistics()
