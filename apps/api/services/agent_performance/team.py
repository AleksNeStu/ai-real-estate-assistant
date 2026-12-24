"""The comparison of one agent with the team around it."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Optional, Sequence

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AgencyMember, AgentAssignment, AgentProfile, Deal, User

from .base import AgentPerformanceBase
from .models import TeamComparison

logger = logging.getLogger(__name__)


def _with(agent_id: str) -> ColumnElement[bool]:
    """The people of the same agency. Who is in none is with the others who are in none."""
    theirs = select(AgencyMember.agency_id).where(AgencyMember.user_id == User.id)
    mine = select(AgencyMember.agency_id).where(AgencyMember.user_id == agent_id)
    return theirs.scalar_subquery().is_not_distinct_from(mine.scalar_subquery())


class TeamMixin(AgentPerformanceBase):
    """The agent measured against the team it belongs to."""

    session: AsyncSession

    async def get_team_comparison(
        self,
        agent_id: str,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None,
    ) -> TeamComparison:
        """Compare agent performance to team averages.

        Args:
            agent_id: The agent's user ID
            period_start: Start of the analysis period
            period_end: End of the analysis period

        Returns:
            TeamComparison with ranking and comparison data
        """
        if period_end is None:
            period_end = datetime.now(UTC)
        if period_start is None:
            period_start = period_end - timedelta(days=30)

        # Get agent name
        agent_query = select(User.full_name, User.email).where(User.id == agent_id)
        result = await self.session.execute(agent_query)
        agent_row = result.fetchone()
        agent_name = agent_row.full_name if agent_row else "Unknown"

        comparison = TeamComparison(
            agent_id=agent_id,
            agent_name=agent_name,
        )

        # Get the agents they work with, and their metrics for ranking
        agents_stats = await self._get_all_agents_stats(period_start, period_end, beside=agent_id)

        if not agents_stats:
            return comparison

        comparison.total_agents = len(agents_stats)

        # Find current agent stats
        agent_stats = None
        for stats in agents_stats:
            if stats["agent_id"] == agent_id:
                agent_stats = stats
                break

        if not agent_stats:
            return comparison

        # Calculate rankings
        sorted_by_deals = sorted(agents_stats, key=lambda x: x["deals"], reverse=True)
        sorted_by_revenue = sorted(agents_stats, key=lambda x: x["revenue"], reverse=True)
        sorted_by_conversion = sorted(
            agents_stats, key=lambda x: x["conversion_rate"], reverse=True
        )

        for i, stats in enumerate(sorted_by_deals, 1):
            if stats["agent_id"] == agent_id:
                comparison.rank_by_deals = i
                break

        for i, stats in enumerate(sorted_by_revenue, 1):
            if stats["agent_id"] == agent_id:
                comparison.rank_by_revenue = i
                break

        for i, stats in enumerate(sorted_by_conversion, 1):
            if stats["agent_id"] == agent_id:
                comparison.rank_by_conversion = i
                break

        # Calculate team averages
        total_deals = sum(s["deals"] for s in agents_stats)
        total_revenue = sum(s["revenue"] for s in agents_stats)

        comparison.team_avg_deals = round(total_deals / len(agents_stats), 1)
        comparison.team_avg_revenue = round(total_revenue / len(agents_stats), 2)

        agents_with_conversion = [s for s in agents_stats if s["conversion_rate"] > 0]
        if agents_with_conversion:
            comparison.team_avg_conversion = round(
                sum(s["conversion_rate"] for s in agents_with_conversion)
                / len(agents_with_conversion),
                1,
            )

        agents_with_time = [s for s in agents_stats if s["avg_time_to_close"]]
        if agents_with_time:
            comparison.team_avg_time_to_close_days = round(
                sum(s["avg_time_to_close"] for s in agents_with_time) / len(agents_with_time), 1
            )

        # Calculate vs average percentages
        if comparison.team_avg_deals > 0:
            comparison.deals_vs_avg_percent = round(
                ((agent_stats["deals"] - comparison.team_avg_deals) / comparison.team_avg_deals)
                * 100,
                1,
            )

        if comparison.team_avg_revenue > 0:
            comparison.revenue_vs_avg_percent = round(
                (
                    (agent_stats["revenue"] - comparison.team_avg_revenue)
                    / comparison.team_avg_revenue
                )
                * 100,
                1,
            )

        if comparison.team_avg_conversion > 0 and agent_stats["conversion_rate"] > 0:
            comparison.conversion_vs_avg_percent = round(
                (
                    (agent_stats["conversion_rate"] - comparison.team_avg_conversion)
                    / comparison.team_avg_conversion
                )
                * 100,
                1,
            )

        if comparison.team_avg_time_to_close_days > 0 and agent_stats["avg_time_to_close"]:
            comparison.time_to_close_vs_avg_percent = round(
                (
                    (agent_stats["avg_time_to_close"] - comparison.team_avg_time_to_close_days)
                    / comparison.team_avg_time_to_close_days
                )
                * 100,
                1,
            )

        return comparison

    async def _get_all_agents_stats(
        self,
        period_start: datetime,
        period_end: datetime,
        agent_ids: Optional[Sequence[str]] = None,
        beside: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Get stats for these agents, or for everybody the office confirmed.

        `beside` is an agent: of the confirmed ones, only those of the same agency.
        """
        # Query to get all agents with deal stats
        query = (
            select(
                User.id.label("agent_id"),
                func.count(Deal.id).filter(Deal.status == "closed").label("deals"),
                func.coalesce(func.sum(Deal.deal_value).filter(Deal.status == "closed"), 0).label(
                    "revenue"
                ),
            )
            .select_from(User)
            .outerjoin(AgentProfile, AgentProfile.user_id == User.id)
            .outerjoin(
                Deal,
                and_(
                    Deal.agent_id == User.id,
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                ),
            )
            .where(
                # Anybody can say they are an agent. The office is made of the
                # agents somebody confirmed, and only they see its averages.
                and_(User.role == "agent", AgentProfile.is_verified.is_(True))
                if agent_ids is None
                else User.id.in_(agent_ids),
                *([] if beside is None else [_with(beside)]),
            )
            .group_by(User.id)
        )

        result = await self.session.execute(query)
        rows = result.fetchall()

        stats = []
        for row in rows:
            # Calculate conversion rate and avg time to close for each agent
            agent_id = row.agent_id

            # Get leads count for conversion
            leads_query = select(func.count(AgentAssignment.id)).where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.assigned_at >= period_start,
                    AgentAssignment.assigned_at <= period_end,
                )
            )
            leads_result = await self.session.execute(leads_query)
            leads_count = leads_result.scalar() or 0

            conversion_rate = 0.0
            if leads_count > 0 and row.deals > 0:
                conversion_rate = round((row.deals / leads_count) * 100, 1)

            # Get avg time to close
            time_query = select(
                func.avg(func.extract("epoch", Deal.closed_at - Deal.offer_submitted_at) / 86400)
            ).where(
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.closed_at.isnot(None),
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            time_result = await self.session.execute(time_query)
            avg_time = time_result.scalar()
            avg_time_float = float(avg_time) if avg_time else None

            stats.append(
                {
                    "agent_id": agent_id,
                    "deals": row.deals or 0,
                    "revenue": float(row.revenue or 0),
                    "conversion_rate": conversion_rate,
                    "avg_time_to_close": avg_time_float,
                }
            )

        return stats
