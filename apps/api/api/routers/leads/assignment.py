"""The assignment of a lead to an agent."""

import logging

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_active_user
from db.database import get_db
from db.models import User
from db.schemas import (
    AgentAssignmentCreate,
    AgentAssignmentResponse,
    BulkAssignRequest,
    BulkOperationResponse,
    BulkStatusUpdateRequest,
)

from ._router import router
from .privacy import _is_demo_actor

logger = logging.getLogger("api.routers.leads")


# The bulk routes are declared before the parameterised ones on purpose: a
# path whose first segment is a parameter catches every route of the same
# shape that comes after it, so POST /leads/bulk/assign was read as an
# assignment for a lead called "bulk".
@router.post(
    "/bulk/assign",
    response_model=BulkOperationResponse,
    summary="Bulk assign leads",
    description="Assign multiple leads to an agent. Admin only.",
)
async def bulk_assign_leads(
    body: BulkAssignRequest,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> BulkOperationResponse:
    """Bulk assign leads to an agent."""
    from . import AgentAssignmentRepository

    if user.role not in ("admin", "superuser") or _is_demo_actor(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can bulk assign leads",
        )

    assignment_repo = AgentAssignmentRepository(session)

    success_count = 0
    failed_ids = []

    for lead_id in body.lead_ids:
        try:
            await assignment_repo.assign_lead_to_agent(
                lead_id=lead_id,
                agent_id=body.agent_id,
                assigned_by=user.id,
                notes=body.notes,
                is_primary=True,
            )
            success_count += 1
        except Exception:
            failed_ids.append(lead_id)

    return BulkOperationResponse(
        success_count=success_count,
        failed_count=len(failed_ids),
        failed_ids=failed_ids if failed_ids else None,
        message=f"Assigned {success_count} leads to agent",
    )


@router.post(
    "/{lead_id}/assign",
    response_model=AgentAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign agent to lead",
    description="Assign an agent to a lead. Admin only.",
)
async def assign_agent(
    lead_id: str,
    body: AgentAssignmentCreate,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> AgentAssignmentResponse:
    """Assign an agent to a lead."""
    from . import AgentAssignmentRepository, LeadRepository

    # The endpoint has always been documented as admin-only. The role check
    # used to let any agent move any lead to any other agent, which is the
    # same object-level hole as the rest of this router: assignment decides
    # who may read and change the lead afterwards.
    if user.role not in ("admin", "superuser") or _is_demo_actor(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can assign leads",
        )

    lead_repo = LeadRepository(session)
    assignment_repo = AgentAssignmentRepository(session)

    # Verify lead exists
    lead = await lead_repo.get_by_id(lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    assignment = await assignment_repo.assign_lead_to_agent(
        lead_id=lead_id,
        agent_id=body.agent_id,
        assigned_by=user.id,
        notes=body.notes,
        is_primary=body.is_primary,
    )

    return AgentAssignmentResponse.model_validate(assignment)


@router.post(
    "/bulk/status",
    response_model=BulkOperationResponse,
    summary="Bulk update status",
    description="Update status for multiple leads.",
)
async def bulk_update_status(
    body: BulkStatusUpdateRequest,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> BulkOperationResponse:
    """Bulk update lead status."""
    from . import LeadTrackingService

    if user.role not in ("admin", "superuser") or _is_demo_actor(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can bulk update lead status",
        )

    tracking_service = LeadTrackingService(session)

    success_count = 0
    failed_ids = []

    for lead_id in body.lead_ids:
        try:
            result = await tracking_service.update_lead_status(lead_id, body.status)
            if result:
                success_count += 1
            else:
                failed_ids.append(lead_id)
        except Exception:
            failed_ids.append(lead_id)

    return BulkOperationResponse(
        success_count=success_count,
        failed_count=len(failed_ids),
        failed_ids=failed_ids if failed_ids else None,
        message=f"Updated status for {success_count} leads",
    )
