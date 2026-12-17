"""The agent performance service itself."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from db.repositories import AgentAssignmentRepository, LeadRepository

from .coaching import CoachingMixin
from .goals import GoalsMixin
from .metrics import MetricsMixin
from .models import AgentMetrics
from .team import TeamMixin
from .trends import TrendsMixin

logger = logging.getLogger(__name__)


class AgentPerformanceService(
    MetricsMixin,
    TeamMixin,
    TrendsMixin,
    GoalsMixin,
    CoachingMixin,
):
    """Service for agent performance analytics."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.lead_repo = LeadRepository(session)
        self.assignment_repo = AgentAssignmentRepository(session)

    async def get_agent_metrics(
        self,
        agent_id: str,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None,
    ) -> AgentMetrics:
        """Calculate comprehensive metrics for an agent.

        Args:
            agent_id: The agent's user ID
            period_start: Start of the analysis period (default: 30 days ago)
            period_end: End of the analysis period (default: now)

        Returns:
            AgentMetrics with all calculated values
        """
        if period_end is None:
            period_end = datetime.now(UTC)
        if period_start is None:
            period_start = period_end - timedelta(days=30)

        metrics = AgentMetrics()

        # Get lead metrics
        await self._calculate_lead_metrics(metrics, agent_id, period_start, period_end)

        # Get deal metrics
        await self._calculate_deal_metrics(metrics, agent_id, period_start, period_end)

        # Get conversion metrics
        await self._calculate_conversion_metrics(metrics, agent_id, period_start, period_end)

        # Get time metrics
        await self._calculate_time_metrics(metrics, agent_id, period_start, period_end)

        # Get financial metrics
        await self._calculate_financial_metrics(metrics, agent_id, period_start, period_end)

        # Get strengths analysis
        await self._calculate_strengths(metrics, agent_id, period_start, period_end)

        # Get period comparison
        await self._calculate_period_comparison(metrics, agent_id, period_start, period_end)

        return metrics
