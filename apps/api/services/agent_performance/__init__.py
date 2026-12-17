"""
Service for calculating agent performance metrics.

This service provides:
- Individual agent metrics (leads, deals, conversion rates)
- Team comparison metrics
- Performance trends over time
- Strength analysis
- Coaching recommendations

The package is split along the seams of the concern:
- `models`: the metrics, the team comparison, the trend and the coaching
  insight structures
- `metrics`: the measurement of one agent over one period
- `team`: the agent measured against the team it belongs to
- `trends`: the performance over time and the agents that stand out
- `goals`: the progress towards the goals set for an agent
- `coaching`: the insights the metrics give an agent
- `service`: the service that ties the concerns together
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Optional, cast

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import (
    AgentAssignment,
    AgentGoal,
    Commission,
    Deal,
    Lead,
    User,
)
from db.repositories import AgentAssignmentRepository, LeadRepository

from .coaching import CoachingMixin
from .goals import GoalsMixin
from .metrics import MetricsMixin
from .models import (
    AgentMetrics,
    CoachingInsight,
    PerformanceTrend,
    TeamComparison,
)
from .service import AgentPerformanceService
from .team import TeamMixin
from .trends import TrendsMixin

# The log records keep the name the module had before the split, so an
# operator's filter on "services.agent_performance" still catches them.
logger = logging.getLogger("services.agent_performance")

__all__ = [
    "UTC",
    "AgentAssignment",
    "AgentAssignmentRepository",
    "AgentGoal",
    "AgentMetrics",
    "AgentPerformanceService",
    "Any",
    "AsyncSession",
    "CoachingInsight",
    "CoachingMixin",
    "Commission",
    "Deal",
    "GoalsMixin",
    "Lead",
    "LeadRepository",
    "MetricsMixin",
    "Optional",
    "PerformanceTrend",
    "TeamComparison",
    "TeamMixin",
    "TrendsMixin",
    "User",
    "and_",
    "cast",
    "datetime",
    "desc",
    "func",
    "logger",
    "select",
    "timedelta",
]
