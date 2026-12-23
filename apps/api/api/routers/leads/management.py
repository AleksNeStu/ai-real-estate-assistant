"""The management of a lead: the reading of it, the export of it, the changing of it."""

import csv
import io
import logging
import re
from datetime import UTC, datetime
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import ensure_lead_access, get_current_active_user, refuse_a_viewer
from db.database import get_db
from db.models import User
from db.schemas import (
    AgentFunnelResponse,
    LeadDetailResponse,
    LeadInteractionResponse,
    LeadListResponse,
    LeadResponse,
    LeadScoreBreakdown,
    LeadScoreResponse,
    LeadUpdate,
    LeadWithScoreResponse,
    MessageResponse,
)

from ._router import router
from .privacy import (
    _is_demo_actor,
    _mask_name,
    _redact_contact,
    _redact_lead_identity,
)

logger = logging.getLogger("api.routers.leads")

# What a spreadsheet would run instead of showing. A telephone number that
# starts with a plus is only a number.
_FORMULA = re.compile(r"[=@\t\r]|[+-](?![\d\s().-]*$)")


def _cell(typed: Optional[str]) -> str:
    """What a visitor typed, for a file that opens in a spreadsheet."""
    text = typed or ""
    return f"'{text}" if _FORMULA.match(text) else text


@router.get(
    "",
    response_model=LeadListResponse,
    summary="List leads",
    description="Get paginated list of leads. Agents see their assigned leads, admins see all.",
)
async def list_leads(
    request: Request,
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status"),
    score_min: Optional[int] = Query(None, ge=0, le=100, description="Minimum score"),
    score_max: Optional[int] = Query(None, ge=0, le=100, description="Maximum score"),
    source: Optional[str] = Query(None, description="Filter by source"),
    has_email: Optional[bool] = Query(None, description="Filter by has email"),
    sort_by: str = Query("score", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> LeadListResponse:
    """List leads with filtering and pagination."""
    from . import AgentAssignmentRepository, LeadRepository, LeadScoreRepository

    lead_repo = LeadRepository(session)
    score_repo = LeadScoreRepository(session)
    assignment_repo = AgentAssignmentRepository(session)

    # Determine agent filter based on role
    agent_id = None
    if user.role not in ("admin", "superuser"):
        # Non-admin users only see their assigned leads
        agent_id = user.id

    offset = (page - 1) * page_size

    # Get leads
    leads = await lead_repo.get_list(
        agent_id=agent_id,
        status=status,
        score_min=score_min,
        score_max=score_max,
        has_email=has_email,
        limit=page_size,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    # Get total count
    total = await lead_repo.count(
        agent_id=agent_id,
        status=status,
        score_min=score_min,
        score_max=score_max,
        has_email=has_email,
    )

    # Build response with scores
    # A demo/anonymous caller must never read another visitor's real contact
    # details, so the contact fields are masked for that actor only.
    redact = _is_demo_actor(user)
    items = []
    for lead in leads:
        latest_score = await score_repo.get_latest_for_lead(lead.id)
        assignment = await assignment_repo.get_primary_for_lead(lead.id)

        if redact:
            visible_email, visible_phone, visible_name = _redact_lead_identity(lead)
        else:
            visible_email, visible_phone, visible_name = lead.email, lead.phone, lead.name

        lead_data = LeadWithScoreResponse(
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
            assigned_agent_id=assignment.agent_id if assignment else None,
            assigned_agent_name=None,  # Would need to join with User
            latest_score=LeadScoreResponse.model_validate(latest_score) if latest_score else None,
            interaction_count=0,  # Would need to count
        )
        items.append(lead_data)

    return LeadListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get(
    "/high-value",
    response_model=list[LeadWithScoreResponse],
    summary="Get high-value leads",
    description="Get leads with scores above threshold (70+).",
)
async def get_high_value_leads(
    threshold: int = Query(70, ge=0, le=100, description="Score threshold"),
    limit: int = Query(50, ge=1, le=200, description="Maximum results"),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> list[LeadWithScoreResponse]:
    """Get high-value leads above score threshold."""
    from . import LeadScoringService

    scoring_service = LeadScoringService(session)

    # Determine agent filter
    agent_id = None if user.role in ("admin", "superuser") else user.id

    leads = await scoring_service.get_high_value_leads(
        threshold=threshold,
        limit=limit,
        assigned_to_agent=agent_id,
    )

    redact = _is_demo_actor(user)
    results = []
    for lead in leads:
        if redact:
            visible_email, visible_phone = _redact_contact(lead.get("email"), lead.get("phone"))
            visible_name = _mask_name(lead.get("name"))
            lead = {
                **lead,
                "email": visible_email,
                "phone": visible_phone,
                "name": visible_name,
            }
        results.append(LeadWithScoreResponse(**lead))
    return results


# The export route is declared before the /{lead_id} routes on purpose: a path
# whose first segment is a parameter catches every route of the same shape
# that comes after it, so GET /leads/export was read as a lead called
# "export".
@router.get(
    "/export",
    summary="Export leads",
    description="Export leads to CSV. An agent gets their own, an administrator all of them.",
)
async def export_leads(
    lead_status: Optional[str] = Query(None, alias="status", description="Filter by status"),
    score_min: Optional[int] = Query(None, description="Minimum score"),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Export leads to CSV."""
    if user.role not in ("agent", "admin", "superuser"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only agents and admins can export leads",
        )

    from . import LeadRepository

    lead_repo = LeadRepository(session)

    # Get all leads matching filters
    leads = await lead_repo.get_list(
        agent_id=user.id if user.role == "agent" else None,
        status=lead_status,
        score_min=score_min,
        limit=10000,  # Max export size
    )

    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)

    # Write header
    writer.writerow(
        [
            "ID",
            "Visitor ID",
            "Email",
            "Name",
            "Phone",
            "Status",
            "Source",
            "Current Score",
            "First Seen",
            "Last Activity",
            "Created At",
            "Consent Given",
            "Budget Min",
            "Budget Max",
        ]
    )

    # Write data rows
    redact = _is_demo_actor(user)
    for lead in leads:
        if redact:
            visible_email, visible_phone, visible_name = _redact_lead_identity(lead)
        else:
            visible_email, visible_phone, visible_name = lead.email, lead.phone, lead.name
        writer.writerow(
            [
                lead.id,
                _cell(lead.visitor_id),
                _cell(visible_email),
                _cell(visible_name),
                _cell(visible_phone),
                lead.status,
                _cell(lead.source),
                lead.current_score,
                lead.first_seen_at.isoformat() if lead.first_seen_at else "",
                lead.last_activity_at.isoformat() if lead.last_activity_at else "",
                lead.created_at.isoformat() if lead.created_at else "",
                lead.consent_given,
                lead.budget_min or "",
                lead.budget_max or "",
            ]
        )

    output.seek(0)

    # Generate filename with timestamp
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"leads_export_{timestamp}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/funnel",
    response_model=AgentFunnelResponse,
    summary="Get agent lead funnel",
    description="Get lead funnel statistics for the current agent or a specified agent. "
    "Shows leads by priority tier and status for visualization.",
)
async def get_agent_funnel(
    agent_id: Optional[str] = Query(
        None, description="Agent ID (admin only, defaults to current user)"
    ),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> AgentFunnelResponse:
    """Get lead funnel visualization data per agent."""
    from . import PrioritizedLeadScoringService

    # Determine which agent's funnel to show
    target_agent = agent_id
    if target_agent is None:
        target_agent = user.id
    elif user.role not in ("admin", "superuser"):
        # Non-admin can only see their own funnel
        target_agent = user.id

    scoring_svc = PrioritizedLeadScoringService(session)
    funnel = await scoring_svc.get_agent_funnel(target_agent)

    return AgentFunnelResponse(**funnel)


@router.get(
    "/{lead_id}",
    response_model=LeadDetailResponse,
    summary="Get lead details",
    description="Get detailed lead information including interactions and score history.",
)
async def get_lead(
    lead_id: str,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> LeadDetailResponse:
    """Get detailed lead information."""
    from . import (
        AgentAssignmentRepository,
        LeadInteractionRepository,
        LeadRepository,
        LeadScoreRepository,
    )

    lead_repo = LeadRepository(session)
    score_repo = LeadScoreRepository(session)
    interaction_repo = LeadInteractionRepository(session)
    assignment_repo = AgentAssignmentRepository(session)

    lead = await lead_repo.get_by_id(lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    # Check access (agents can only see their assigned leads)
    await ensure_lead_access(user, session, lead_id)

    # Get related data
    latest_score = await score_repo.get_latest_for_lead(lead_id)
    score_history = await score_repo.get_history_for_lead(lead_id, limit=10)
    interactions = await interaction_repo.get_by_lead(lead_id, limit=20)
    assignment = await assignment_repo.get_primary_for_lead(lead_id)

    if _is_demo_actor(user):
        visible_email, visible_phone, visible_name = _redact_lead_identity(lead)
    else:
        visible_email, visible_phone, visible_name = lead.email, lead.phone, lead.name

    return LeadDetailResponse(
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
        assigned_agent_id=assignment.agent_id if assignment else None,
        assigned_agent_name=None,
        latest_score=LeadScoreResponse.model_validate(latest_score) if latest_score else None,
        interaction_count=len(interactions),
        recent_interactions=[
            LeadInteractionResponse(
                id=i.id,
                lead_id=i.lead_id,
                interaction_type=i.interaction_type,
                property_id=i.property_id,
                search_query=i.search_query,
                created_at=i.created_at,
            )
            for i in interactions
        ],
        score_history=[
            LeadScoreResponse(
                id=s.id,
                lead_id=s.lead_id,
                total_score=s.total_score,
                search_activity_score=s.search_activity_score,
                engagement_score=s.engagement_score,
                intent_score=s.intent_score,
                score_factors=s.score_factors,
                recommendations=s.recommendations,
                model_version=s.model_version,
                calculated_at=s.calculated_at,
            )
            for s in score_history
        ],
    )


@router.get(
    "/{lead_id}/score",
    response_model=LeadScoreBreakdown,
    summary="Get lead score breakdown",
    description="Get detailed score breakdown with factors and recommendations.",
)
async def get_lead_score(
    lead_id: str,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> LeadScoreBreakdown:
    """Get detailed lead score breakdown."""
    from . import LeadScoringService

    # The breakdown belongs to the lead, so the caller must own the lead:
    # a score factor set and its recommendations are the agent's view of
    # their own pipeline, not a free read on every visitor in the database.
    await ensure_lead_access(user, session, lead_id)

    scoring_service = LeadScoringService(session)

    breakdown = await scoring_service.get_lead_score_breakdown(lead_id)
    if not breakdown:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    latest = breakdown.get("latest_score")
    if not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No score available for lead",
        )

    return LeadScoreBreakdown(
        total_score=latest["total_score"],
        components={
            "search_activity": latest["search_activity_score"],
            "engagement": latest["engagement_score"],
            "intent": latest["intent_score"],
        },
        factors=latest["score_factors"],
        weights={
            "search_activity": 0.25,
            "engagement": 0.35,
            "intent": 0.40,
        },
        recommendations=latest.get("recommendations", []),
        percentile=None,  # Would need to calculate
    )


@router.patch(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Update lead",
    description="Update lead information.",
    dependencies=[Depends(refuse_a_viewer)],
)
async def update_lead(
    lead_id: str,
    body: LeadUpdate,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> LeadResponse:
    """Update lead information."""
    from . import LeadRepository

    lead_repo = LeadRepository(session)

    lead = await lead_repo.get_by_id(lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    # Check access
    await ensure_lead_access(user, session, lead_id)

    updated_lead = await lead_repo.update(lead, **body.model_dump(exclude_unset=True))

    response = LeadResponse.model_validate(updated_lead)
    if _is_demo_actor(user):
        visible_email, visible_phone, visible_name = _redact_lead_identity(updated_lead)
        response.email = visible_email
        response.phone = visible_phone
        response.name = visible_name
    return response


@router.patch(
    "/{lead_id}/status",
    response_model=LeadResponse,
    summary="Update lead status",
    description="Update lead status (new, contacted, qualified, converted, lost).",
    dependencies=[Depends(refuse_a_viewer)],
)
async def update_lead_status(
    lead_id: str,
    new_status: str = Query(..., alias="status", description="New status"),
    notes: Optional[str] = Query(None, description="Status change notes"),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> LeadResponse:
    """Update lead status."""
    from . import LeadTrackingService

    valid_statuses = ["new", "contacted", "qualified", "converted", "lost"]
    if new_status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {valid_statuses}",
        )

    # The status of a lead, and the note that travels with it, belong to the
    # lead. The check runs before the change, so a caller who does not own the
    # lead neither moves it nor writes a status_change interaction into it.
    await ensure_lead_access(user, session, lead_id)

    tracking_service = LeadTrackingService(session)
    lead = await tracking_service.update_lead_status(lead_id, new_status, notes)

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    response = LeadResponse.model_validate(lead)
    if _is_demo_actor(user):
        visible_email, visible_phone, visible_name = _redact_lead_identity(lead)
        response.email = visible_email
        response.phone = visible_phone
        response.name = visible_name
    return response


@router.delete(
    "/{lead_id}",
    response_model=MessageResponse,
    summary="Delete lead data",
    description="Delete all lead data (GDPR right to be forgotten).",
)
async def delete_lead(
    lead_id: str,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Delete lead and all associated data."""
    from . import LeadRepository

    if user.role not in ("admin", "superuser"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can delete leads",
        )

    # The demo account carries the admin role, and on a demo deployment it
    # answers for every anonymous visitor - so the role check above is not a
    # gate there. A deletion is the one write that cannot be undone, so it
    # needs an administrator who really is one: an account of the deployment,
    # reached through its own sign-in. The demo account is not one.
    if _is_demo_actor(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a signed-in administrator can delete a lead",
        )

    lead_repo = LeadRepository(session)
    lead = await lead_repo.get_by_id(lead_id)

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    await lead_repo.delete(lead)

    return MessageResponse(
        message="Lead deleted successfully",
        detail=f"All data for lead {lead_id} has been permanently removed",
    )
