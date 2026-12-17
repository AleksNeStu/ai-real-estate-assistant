"""
Service for scoring leads based on behavioral signals.

This service implements the lead scoring algorithm with:
- Search activity scoring
- Engagement scoring
- Intent scoring
- Budget fit analysis (Task #113)
- Urgency scoring from timeline signals (Task #113)
- Composite scoring with explainability

The package is split along the seams of the concern:
- `models`: the scoring factors, the score breakdown and the prioritised
  input/result structures
- `engine`: the behavioural scoring engine and its weights
- `service`: the high-level service that stores scores and reports on them
- `prioritized`: the prioritised scoring (budget fit, urgency, engagement)
"""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from core.security_utils import sanitize_for_log
from db.models import Lead, LeadScore
from db.repositories import (
    AgentAssignmentRepository,
    LeadInteractionRepository,
    LeadRepository,
    LeadScoreRepository,
)

from .engine import CURRENT_MODEL_VERSION, SCORING_WEIGHTS, LeadScoringEngine
from .models import (
    LeadScoringInput,
    PrioritizedScoreResult,
    ScoreBreakdown,
    ScoringFactors,
)
from .prioritized import PRIORITY_WEIGHTS, PrioritizedLeadScoringService
from .service import LeadScoringService

# The log records keep the name the module had before the split, so an
# operator's filter on "services.lead_scoring" still catches them.
logger = logging.getLogger("services.lead_scoring")

__all__ = [
    "AgentAssignmentRepository",
    "Any",
    "AsyncSession",
    "CURRENT_MODEL_VERSION",
    "Lead",
    "LeadInteractionRepository",
    "LeadRepository",
    "LeadScore",
    "LeadScoreRepository",
    "LeadScoringEngine",
    "LeadScoringInput",
    "LeadScoringService",
    "Optional",
    "PRIORITY_WEIGHTS",
    "PrioritizedLeadScoringService",
    "PrioritizedScoreResult",
    "SCORING_WEIGHTS",
    "ScoreBreakdown",
    "ScoringFactors",
    "UTC",
    "dataclass",
    "datetime",
    "field",
    "logger",
    "logging",
    "sanitize_for_log",
]
