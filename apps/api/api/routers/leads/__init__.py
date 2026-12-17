"""Lead Scoring and Tracking API endpoints.

The package is split along the seams of the concern:
- `_router`: the router every part registers its routes on, and the limits
  the public routes carry
- `privacy`: the redaction of the contact details of a lead
- `capture`: the public capture endpoints - a visitor interaction, a visitor
- `scoring`: the scoring of a lead and the administration of the scores
- `management`: the reading of a lead, the export of it and the changing of it
- `assignment`: the assignment of a lead to an agent

Every part registers its routes on the one router of `_router`, so the OpenAPI
document and the route matching are the ones the endpoints had when they lived
in a single module. The names the endpoints are built on - the repositories,
the services and the schemas - are attributes of this package, and a part
reads them through it, so a test that patches one of them here reaches the
endpoint that uses it.
"""

from api.deps.auth import (
    ensure_lead_access,
    get_current_active_user,
    get_current_user_optional,
)
from api.middleware.rate_limit import per_ip_route_limit
from core.security_utils import sanitize_for_log
from db.database import get_db
from db.models import User
from db.repositories import (
    AgentAssignmentRepository,
    LeadInteractionRepository,
    LeadRepository,
    LeadScoreRepository,
)
from db.schemas import (
    AgentAssignmentCreate,
    AgentAssignmentResponse,
    AgentFunnelResponse,
    BulkAssignRequest,
    BulkOperationResponse,
    BulkStatusUpdateRequest,
    CreateAndScoreLeadRequest,
    LeadCreate,
    LeadDetailResponse,
    LeadInteractionResponse,
    LeadListResponse,
    LeadResponse,
    LeadScoreBreakdown,
    LeadScoreInputSchema,
    LeadScoreResponse,
    LeadUpdate,
    LeadWithScoreResponse,
    MessageResponse,
    PrioritizedScoreResponse,
    RecalculateScoresRequest,
    RecalculateScoresResponse,
    TrackInteractionRequest,
)
from notifications.lead_alerts import lead_alert_recipient, send_lead_alert
from services.lead_scoring import (
    LeadScoringInput,
    LeadScoringService,
    PrioritizedLeadScoringService,
)
from services.lead_tracking import LeadTrackingService

from . import assignment, capture, management, privacy, scoring
from ._router import _LEAD_LIMIT, _VISITOR_LIMIT, router
from .assignment import (
    assign_agent,
    bulk_assign_leads,
    bulk_update_status,
)
from .capture import (
    _notify_operator_of_new_lead,
    get_or_create_visitor,
    track_interaction,
)
from .management import (
    delete_lead,
    export_leads,
    get_agent_funnel,
    get_high_value_leads,
    get_lead,
    get_lead_score,
    list_leads,
    update_lead,
    update_lead_status,
)
from .privacy import (
    DEMO_USER_EMAIL,
    DEMO_USER_ID,
    _capture_merge_keys,
    _is_demo_actor,
    _mask_email,
    _mask_name,
    _mask_phone,
    _redact_contact,
    _redact_lead_identity,
)
from .scoring import (
    create_and_score_lead,
    get_scoring_statistics,
    recalculate_scores,
    score_lead_data,
)

__all__ = [
    "DEMO_USER_EMAIL",
    "DEMO_USER_ID",
    "AgentAssignmentCreate",
    "AgentAssignmentRepository",
    "AgentAssignmentResponse",
    "AgentFunnelResponse",
    "BulkAssignRequest",
    "BulkOperationResponse",
    "BulkStatusUpdateRequest",
    "CreateAndScoreLeadRequest",
    "LeadCreate",
    "LeadDetailResponse",
    "LeadInteractionRepository",
    "LeadInteractionResponse",
    "LeadListResponse",
    "LeadRepository",
    "LeadResponse",
    "LeadScoreBreakdown",
    "LeadScoreInputSchema",
    "LeadScoreRepository",
    "LeadScoreResponse",
    "LeadScoringInput",
    "LeadScoringService",
    "LeadTrackingService",
    "LeadUpdate",
    "LeadWithScoreResponse",
    "MessageResponse",
    "PrioritizedLeadScoringService",
    "PrioritizedScoreResponse",
    "RecalculateScoresRequest",
    "RecalculateScoresResponse",
    "TrackInteractionRequest",
    "User",
    "_LEAD_LIMIT",
    "_VISITOR_LIMIT",
    "_capture_merge_keys",
    "_is_demo_actor",
    "_mask_email",
    "_mask_name",
    "_mask_phone",
    "_notify_operator_of_new_lead",
    "_redact_contact",
    "_redact_lead_identity",
    "assign_agent",
    "assignment",
    "bulk_assign_leads",
    "bulk_update_status",
    "capture",
    "create_and_score_lead",
    "delete_lead",
    "ensure_lead_access",
    "export_leads",
    "get_agent_funnel",
    "get_current_active_user",
    "get_current_user_optional",
    "get_db",
    "get_high_value_leads",
    "get_lead",
    "get_lead_score",
    "get_or_create_visitor",
    "get_scoring_statistics",
    "lead_alert_recipient",
    "list_leads",
    "management",
    "per_ip_route_limit",
    "privacy",
    "recalculate_scores",
    "router",
    "sanitize_for_log",
    "score_lead_data",
    "scoring",
    "send_lead_alert",
    "track_interaction",
    "update_lead",
    "update_lead_status",
]
