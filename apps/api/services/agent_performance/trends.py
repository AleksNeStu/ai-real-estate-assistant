"""The performance of the team over time, and the agents that stand out."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Optional, Sequence, cast

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AgentAssignment, Deal, User

from .base import AgentPerformanceBase
from .models import PerformanceTrend

logger = logging.getLogger(__name__)


class TrendsMixin(AgentPerformanceBase):
    """The performance of an agent, and of the team, over time."""

    session: AsyncSession

    async def get_performance_trends(
        self,
        agent_id: str,
        interval: str = "month",  # day, week, month, quarter
        periods: int = 12,
    ) -> list[PerformanceTrend]:
        """Get performance trends over time.

        Args:
            agent_id: The agent's user ID
            interval: Time interval (day, week, month, quarter)
            periods: Number of periods to return

        Returns:
            List of PerformanceTrend data points
        """
        trends = []
        now = datetime.now(UTC)

        # Calculate period boundaries
        for i in range(periods - 1, -1, -1):
            if interval == "day":
                period_end = now - timedelta(days=i)
                period_start = period_end - timedelta(days=1)
                period_label = period_start.strftime("%Y-%m-%d")
            elif interval == "week":
                period_end = now - timedelta(weeks=i)
                period_start = period_end - timedelta(weeks=1)
                period_label = period_start.strftime("%Y-W%W")
            elif interval == "quarter":
                # Approximate quarter calculation
                period_end = now - timedelta(days=i * 90)
                period_start = period_end - timedelta(days=90)
                quarter = (period_start.month - 1) // 3 + 1
                period_label = f"{period_start.year}-Q{quarter}"
            else:  # month (default)
                period_end = now - timedelta(days=i * 30)
                period_start = period_end - timedelta(days=30)
                period_label = period_start.strftime("%Y-%m")

            # Get leads for this period
            leads_query = select(func.count(AgentAssignment.id)).where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.assigned_at >= period_start,
                    AgentAssignment.assigned_at <= period_end,
                )
            )
            result = await self.session.execute(leads_query)
            leads_count = cast(int, result.scalar() or 0)

            # Get closed deals for this period
            deals_query = select(
                func.count(Deal.id).label("count"),
                func.coalesce(func.sum(Deal.deal_value), 0).label("value"),
            ).where(
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            result = await self.session.execute(deals_query)
            deals_row = result.fetchone()

            deals_closed = cast(int, deals_row.count) if deals_row else 0
            revenue = float(deals_row.value) if deals_row else 0.0  # type: ignore[misc]

            # Calculate conversion rate
            conversion_rate = 0.0
            if leads_count > 0 and deals_closed > 0:  # type: ignore[operator]
                conversion_rate = round((deals_closed / leads_count) * 100, 1)

            # Calculate average deal value
            avg_deal_value = 0.0
            if deals_closed > 0:  # type: ignore[operator]
                avg_deal_value = round(revenue / deals_closed, 2)  # type: ignore[operator]

            trends.append(
                PerformanceTrend(
                    period=period_label,
                    period_start=period_start,
                    period_end=period_end,
                    leads=leads_count,
                    deals_closed=deals_closed,  # type: ignore[arg-type]
                    revenue=revenue,
                    conversion_rate=conversion_rate,
                    avg_deal_value=avg_deal_value,
                )
            )

        return trends

    async def get_top_performers(
        self,
        metric: str = "deals",  # deals, revenue, conversion
        limit: int = 10,
        period_days: int = 30,
        agent_ids: Optional[Sequence[str]] = None,
    ) -> list[dict[str, Any]]:
        """Get top performing agents by metric.

        Args:
            metric: The metric to rank by
            limit: Maximum number of results
            period_days: Number of days to analyze
            agent_ids: Only these agents

        Returns:
            List of top performers with their stats
        """
        period_end = datetime.now(UTC)
        period_start = period_end - timedelta(days=period_days)

        agents_stats = await self._get_all_agents_stats(period_start, period_end, agent_ids)

        # Sort by the requested metric
        if metric == "revenue":
            sorted_agents = sorted(agents_stats, key=lambda x: x["revenue"], reverse=True)
        elif metric == "conversion":
            sorted_agents = sorted(agents_stats, key=lambda x: x["conversion_rate"], reverse=True)
        else:  # deals (default)
            sorted_agents = sorted(agents_stats, key=lambda x: x["deals"], reverse=True)

        # Get agent names
        performers = []
        for i, stats in enumerate(sorted_agents[:limit], 1):
            agent_query = select(User.full_name, User.email).where(User.id == stats["agent_id"])
            result = await self.session.execute(agent_query)
            agent_row = result.fetchone()

            performers.append(
                {
                    "agent_id": stats["agent_id"],
                    "agent_name": (agent_row and (agent_row.full_name or agent_row.email))
                    or "Unknown",
                    "agent_email": agent_row.email if agent_row else None,
                    "metric_value": stats[metric]
                    if metric != "conversion"
                    else stats["conversion_rate"],
                    "rank": i,
                }
            )

        return performers

    async def get_agents_needing_support(
        self,
        threshold_days: int = 30,
        agent_ids: Optional[Sequence[str]] = None,
    ) -> list[dict[str, Any]]:
        """Identify agents who may need coaching support.

        Args:
            threshold_days: Days without a deal to flag as needing support
            agent_ids: Only these agents

        Returns:
            List of agents needing support with suggested actions
        """
        period_end = datetime.now(UTC)
        period_start = period_end - timedelta(days=threshold_days)

        # Find agents with no closed deals in the period
        query = select(
            User.id,
            User.full_name,
            User.email,
        ).where(User.role == "agent" if agent_ids is None else User.id.in_(agent_ids))

        result = await self.session.execute(query)
        all_agents = result.fetchall()

        agents_needing_support = []

        for agent in all_agents:
            # Check for closed deals
            deals_query = select(func.count(Deal.id)).where(
                and_(
                    Deal.agent_id == agent.id,
                    Deal.status == "closed",
                    Deal.closed_at >= period_start,
                )
            )
            # Each query gets its own result variable. One variable reused
            # for all of them binds the type of the FIRST query to every
            # later use, so the counts read as strings and the date reads
            # as a string too - which the type check caught once sqlalchemy
            # started typing select() precisely.
            deals_result = await self.session.execute(deals_query)
            closed_count = deals_result.scalar() or 0

            if closed_count == 0:
                # Get last deal date
                last_deal_query = select(func.max(Deal.closed_at)).where(
                    and_(
                        Deal.agent_id == agent.id,
                        Deal.status == "closed",
                    )
                )
                last_deal_result = await self.session.execute(last_deal_query)
                last_deal_at = last_deal_result.scalar()

                # Calculate days without deal
                if last_deal_at:
                    # SQLite gives a moment back without its zone.
                    if last_deal_at.tzinfo is None:
                        last_deal_at = last_deal_at.replace(tzinfo=UTC)
                    days_without = (period_end - last_deal_at).days
                else:
                    days_without = 999  # Never closed a deal

                # Get current leads count
                leads_query = select(func.count(AgentAssignment.id)).where(
                    and_(
                        AgentAssignment.agent_id == agent.id,
                        AgentAssignment.is_active.is_(True),
                    )
                )
                leads_result = await self.session.execute(leads_query)
                total_leads = leads_result.scalar() or 0

                # Calculate conversion rate
                conversion_rate = 0.0
                if total_leads > 0:
                    total_closed_query = select(func.count(Deal.id)).where(
                        and_(
                            Deal.agent_id == agent.id,
                            Deal.status == "closed",
                        )
                    )
                    total_closed_result = await self.session.execute(total_closed_query)
                    total_closed = total_closed_result.scalar() or 0
                    conversion_rate = round((total_closed / total_leads) * 100, 1)

                # Generate suggested actions
                suggested_actions = []
                if total_leads == 0:
                    suggested_actions.append("Assign leads to this agent")
                elif total_leads > 10 and conversion_rate < 5:
                    suggested_actions.append("Review lead qualification process")
                    suggested_actions.append("Schedule one-on-one coaching")
                else:
                    suggested_actions.append("Review recent lost opportunities")
                    suggested_actions.append("Pair with top performer for mentoring")

                agents_needing_support.append(
                    {
                        "agent_id": agent.id,
                        "agent_name": agent.full_name or agent.email or "Unknown",
                        "agent_email": agent.email,
                        "days_without_deal": days_without,
                        "total_leads": total_leads,
                        "conversion_rate": conversion_rate,
                        "last_deal_at": last_deal_at,
                        "suggested_actions": suggested_actions,
                    }
                )

        # Sort by days without deal (most urgent first)
        agents_needing_support.sort(key=lambda x: x["days_without_deal"], reverse=True)

        return agents_needing_support
