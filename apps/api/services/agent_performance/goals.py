"""The progress of an agent towards the goals that were set for them."""

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AgentAssignment, AgentGoal, Commission, Deal

from .base import AgentPerformanceBase

logger = logging.getLogger(__name__)


class GoalsMixin(AgentPerformanceBase):
    """The goals of an agent and how far along they are."""

    session: AsyncSession

    async def get_goal_progress(
        self,
        agent_id: str,
    ) -> list[dict[str, Any]]:
        """Get progress towards goals.

        Args:
            agent_id: The agent's user ID

        Returns:
            List of goal progress data
        """
        now = datetime.now(UTC)

        # Get active goals
        query = (
            select(AgentGoal)
            .where(
                and_(
                    AgentGoal.agent_id == agent_id,
                    AgentGoal.is_active.is_(True),
                    AgentGoal.period_start <= now,
                    AgentGoal.period_end >= now,
                )
            )
            .order_by(AgentGoal.period_end)
        )

        result = await self.session.execute(query)
        goals = result.scalars().all()

        goal_progress = []
        for goal in goals:
            # Calculate current value based on goal type
            current_value = await self._calculate_goal_current_value(
                agent_id, goal.goal_type, goal.period_start, goal.period_end
            )

            # Update the goal's current value in memory
            progress_percent = 0.0
            if goal.target_value > 0:
                progress_percent = min(100.0, (current_value / goal.target_value) * 100)

            days_remaining = (goal.period_end - now).days

            goal_progress.append(
                {
                    "id": goal.id,
                    "goal_type": goal.goal_type,
                    "target_value": goal.target_value,
                    "current_value": current_value,
                    "progress_percent": round(progress_percent, 1),
                    "period_type": goal.period_type,
                    "period_start": goal.period_start,
                    "period_end": goal.period_end,
                    "is_achieved": progress_percent >= 100,
                    "days_remaining": max(0, days_remaining),
                }
            )

        return goal_progress

    async def _calculate_goal_current_value(
        self,
        agent_id: str,
        goal_type: str,
        period_start: datetime,
        period_end: datetime,
    ) -> float:
        """Calculate current value for a goal based on its type."""
        if goal_type == "leads":
            query = select(func.count(AgentAssignment.id)).where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.assigned_at >= period_start,
                    AgentAssignment.assigned_at <= period_end,
                )
            )
            result = await self.session.execute(query)
            return float(result.scalar() or 0)

        elif goal_type == "deals":
            query = select(func.count(Deal.id)).where(
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            result = await self.session.execute(query)
            return float(result.scalar() or 0)

        elif goal_type == "revenue":
            query = select(func.sum(Deal.deal_value)).where(  # type: ignore[assignment]
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            result = await self.session.execute(query)
            return float(result.scalar() or 0)

        elif goal_type == "gci":
            query = select(func.sum(Commission.commission_amount)).where(  # type: ignore[assignment]
                and_(
                    Commission.agent_id == agent_id,
                    Commission.status.in_(["paid", "approved"]),
                )
            )
            result = await self.session.execute(query)
            return float(result.scalar() or 0)

        return 0.0
