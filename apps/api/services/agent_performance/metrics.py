"""The metrics of one agent over one period."""

import logging
from datetime import datetime, timedelta

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AgentAssignment, Commission, Deal, Lead

from .base import AgentPerformanceBase
from .models import AgentMetrics

logger = logging.getLogger(__name__)


class MetricsMixin(AgentPerformanceBase):
    """The measurement of one agent over one period."""

    session: AsyncSession

    async def _calculate_lead_metrics(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate lead-related metrics."""
        # Total leads assigned (active assignments)
        total_leads_query = select(func.count(AgentAssignment.id)).where(
            and_(
                AgentAssignment.agent_id == agent_id,
                AgentAssignment.is_active.is_(True),
            )
        )
        result = await self.session.execute(total_leads_query)
        metrics.total_leads = result.scalar() or 0

        # Active leads (leads with recent activity)
        week_ago = period_end - timedelta(days=7)
        active_leads_query = (
            select(func.count(func.distinct(AgentAssignment.lead_id)))
            .select_from(AgentAssignment)
            .join(Lead, AgentAssignment.lead_id == Lead.id)
            .where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.is_active.is_(True),
                    Lead.last_activity_at >= week_ago,
                )
            )
        )
        result = await self.session.execute(active_leads_query)
        metrics.active_leads = result.scalar() or 0

        # New leads this week
        new_leads_query = select(func.count(AgentAssignment.id)).where(
            and_(
                AgentAssignment.agent_id == agent_id,
                AgentAssignment.assigned_at >= week_ago,
            )
        )
        result = await self.session.execute(new_leads_query)
        metrics.new_leads_week = result.scalar() or 0

        # High value leads (score >= 70)
        high_value_query = (
            select(func.count(func.distinct(AgentAssignment.lead_id)))
            .select_from(AgentAssignment)
            .join(Lead, AgentAssignment.lead_id == Lead.id)
            .where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.is_active.is_(True),
                    Lead.current_score >= 70,
                )
            )
        )
        result = await self.session.execute(high_value_query)
        metrics.high_value_leads = result.scalar() or 0

        # Average lead score
        avg_score_query = (
            select(func.avg(Lead.current_score))
            .select_from(AgentAssignment)
            .join(Lead, AgentAssignment.lead_id == Lead.id)
            .where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.is_active.is_(True),
                )
            )
        )
        result = await self.session.execute(avg_score_query)
        metrics.avg_lead_score = float(result.scalar() or 0)

    async def _calculate_deal_metrics(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate deal-related metrics."""
        # Total deals in period
        total_query = select(func.count(Deal.id)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.offer_submitted_at >= period_start,
                Deal.offer_submitted_at <= period_end,
            )
        )
        result = await self.session.execute(total_query)
        metrics.total_deals = result.scalar() or 0

        # Active deals (not closed or fell through)
        active_query = select(func.count(Deal.id)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status.in_(["offer_submitted", "offer_accepted", "contract_signed"]),
            )
        )
        result = await self.session.execute(active_query)
        metrics.active_deals = result.scalar() or 0

        # Closed deals
        closed_query = select(func.count(Deal.id)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "closed",
                Deal.closed_at >= period_start,
                Deal.closed_at <= period_end,
            )
        )
        result = await self.session.execute(closed_query)
        metrics.closed_deals = result.scalar() or 0

        # Fell through deals
        fell_through_query = select(func.count(Deal.id)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "fell_through",
                Deal.offer_submitted_at >= period_start,
                Deal.offer_submitted_at <= period_end,
            )
        )
        result = await self.session.execute(fell_through_query)
        metrics.fell_through_deals = result.scalar() or 0

    async def _calculate_conversion_metrics(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate conversion rate metrics."""
        # Lead to qualified rate
        qualified_query = (
            select(func.count(func.distinct(AgentAssignment.lead_id)))
            .select_from(AgentAssignment)
            .join(Lead, AgentAssignment.lead_id == Lead.id)
            .where(
                and_(
                    AgentAssignment.agent_id == agent_id,
                    AgentAssignment.assigned_at >= period_start,
                    AgentAssignment.assigned_at <= period_end,
                    Lead.status.in_(["qualified", "converted"]),
                )
            )
        )
        result = await self.session.execute(qualified_query)
        qualified_count = result.scalar() or 0

        if metrics.total_leads > 0:
            metrics.lead_to_qualified_rate = round((qualified_count / metrics.total_leads) * 100, 1)

        # Qualified to deal rate
        if qualified_count > 0 and metrics.closed_deals > 0:
            metrics.qualified_to_deal_rate = round(
                (metrics.closed_deals / qualified_count) * 100, 1
            )

        # Overall conversion rate
        total_assigned = metrics.total_leads
        if total_assigned > 0 and metrics.closed_deals > 0:
            metrics.overall_conversion_rate = round(
                (metrics.closed_deals / total_assigned) * 100, 1
            )

    async def _calculate_time_metrics(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate time-based metrics."""
        # Average time to close (for closed deals)
        closed_deals_query = select(Deal.offer_submitted_at, Deal.closed_at).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "closed",
                Deal.closed_at.isnot(None),
                Deal.closed_at >= period_start,
                Deal.closed_at <= period_end,
            )
        )
        result = await self.session.execute(closed_deals_query)
        deals = result.fetchall()

        if deals:
            total_days = 0
            for deal in deals:
                if deal.closed_at and deal.offer_submitted_at:
                    delta = deal.closed_at - deal.offer_submitted_at
                    total_days += delta.total_seconds() / 86400  # seconds to days
            metrics.avg_time_to_close_days = round(total_days / len(deals), 1)

    async def _calculate_financial_metrics(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate financial metrics."""
        # Total deal value (closed deals)
        value_query = select(func.sum(Deal.deal_value)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "closed",
                Deal.closed_at >= period_start,
                Deal.closed_at <= period_end,
            )
        )
        result = await self.session.execute(value_query)
        metrics.total_deal_value = float(result.scalar() or 0)

        # Average deal value
        if metrics.closed_deals > 0:
            metrics.avg_deal_value = round(metrics.total_deal_value / metrics.closed_deals, 2)

        # Commission metrics
        total_commission_query = select(func.sum(Commission.commission_amount)).where(
            and_(
                Commission.agent_id == agent_id,
                Commission.status.in_(["paid", "approved"]),
            )
        )
        result = await self.session.execute(total_commission_query)
        metrics.total_commission = float(result.scalar() or 0)

        pending_commission_query = select(func.sum(Commission.commission_amount)).where(
            and_(
                Commission.agent_id == agent_id,
                Commission.status == "pending",
            )
        )
        result = await self.session.execute(pending_commission_query)
        metrics.pending_commission = float(result.scalar() or 0)

    async def _calculate_strengths(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate agent strengths based on closed deals."""
        # Top property types
        property_types_query = (
            select(
                Deal.property_type,
                func.count(Deal.id).label("count"),
            )
            .where(
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.property_type.isnot(None),
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            .group_by(Deal.property_type)
            .order_by(desc("count"))
            .limit(5)
        )
        result = await self.session.execute(property_types_query)
        rows = result.fetchall()

        total = sum(row.count for row in rows) if rows else 0  # type: ignore[misc]
        metrics.top_property_types = [
            {
                "type": row.property_type,
                "count": row.count,  # type: ignore[misc]
                "percentage": round((row.count / total) * 100, 1) if total > 0 else 0,  # type: ignore[operator]
            }
            for row in rows
        ]

        # Top locations (cities)
        locations_query = (
            select(
                Deal.property_city,
                func.count(Deal.id).label("count"),
            )
            .where(
                and_(
                    Deal.agent_id == agent_id,
                    Deal.status == "closed",
                    Deal.property_city.isnot(None),
                    Deal.closed_at >= period_start,
                    Deal.closed_at <= period_end,
                )
            )
            .group_by(Deal.property_city)
            .order_by(desc("count"))
            .limit(5)
        )
        result = await self.session.execute(locations_query)
        rows = result.fetchall()

        total = sum(row.count for row in rows) if rows else 0  # type: ignore[misc]
        metrics.top_locations = [
            {
                "location": row.property_city,
                "count": row.count,  # type: ignore[misc]
                "percentage": round((row.count / total) * 100, 1) if total > 0 else 0,  # type: ignore[operator]
            }
            for row in rows
        ]

    async def _calculate_period_comparison(
        self,
        metrics: AgentMetrics,
        agent_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> None:
        """Calculate comparison to previous period."""
        period_length = (period_end - period_start).days
        prev_start = period_start - timedelta(days=period_length)
        prev_end = period_start

        # Previous period closed deals
        prev_deals_query = select(func.count(Deal.id)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "closed",
                Deal.closed_at >= prev_start,
                Deal.closed_at <= prev_end,
            )
        )
        result = await self.session.execute(prev_deals_query)
        prev_deals = result.scalar() or 0

        if prev_deals > 0:
            change = ((metrics.closed_deals - prev_deals) / prev_deals) * 100
            metrics.deals_change_percent = round(change, 1)

        # Previous period revenue
        prev_revenue_query = select(func.sum(Deal.deal_value)).where(
            and_(
                Deal.agent_id == agent_id,
                Deal.status == "closed",
                Deal.closed_at >= prev_start,
                Deal.closed_at <= prev_end,
            )
        )
        result = await self.session.execute(prev_revenue_query)
        prev_revenue = float(result.scalar() or 0)

        if prev_revenue > 0:
            change = ((metrics.total_deal_value - prev_revenue) / prev_revenue) * 100
            metrics.revenue_change_percent = round(change, 1)
