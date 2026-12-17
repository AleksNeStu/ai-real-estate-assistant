"""The coaching insights the service draws out of the metrics."""

import logging

from .base import AgentPerformanceBase
from .models import CoachingInsight

logger = logging.getLogger(__name__)


class CoachingMixin(AgentPerformanceBase):
    """The insights an agent can act on."""

    async def get_coaching_insights(
        self,
        agent_id: str,
    ) -> list[CoachingInsight]:
        """Generate AI-powered coaching insights.

        Args:
            agent_id: The agent's user ID

        Returns:
            List of CoachingInsight with actionable recommendations
        """
        insights = []

        # Get current metrics
        metrics = await self.get_agent_metrics(agent_id)

        # Strength insights
        if metrics.closed_deals > 5:
            insights.append(
                CoachingInsight(
                    category="strength",
                    title="Consistent Deal Closer",
                    description=f"You've closed {metrics.closed_deals} deals in the analysis period.",
                    actionable_recommendation="Continue your current approach with lead follow-ups.",
                    priority=3,
                )
            )

        if metrics.avg_lead_score > 60:
            insights.append(
                CoachingInsight(
                    category="strength",
                    title="Quality Lead Pipeline",
                    description=f"Your leads have an average score of {metrics.avg_lead_score:.0f}.",
                    actionable_recommendation="Focus on converting high-score leads first.",
                    priority=3,
                )
            )

        if metrics.top_property_types:
            top_type = metrics.top_property_types[0]
            insights.append(
                CoachingInsight(
                    category="strength",
                    title=f"{top_type['type']} Specialist",
                    description=f"{top_type['percentage']:.0f}% of your deals are {top_type['type']} properties.",
                    actionable_recommendation="Position yourself as a specialist in this property type.",
                    priority=2,
                )
            )

        # Improvement insights
        if metrics.avg_time_to_close_days and metrics.avg_time_to_close_days > 60:
            insights.append(
                CoachingInsight(
                    category="improvement",
                    title="Reduce Time to Close",
                    description=f"Your average time to close is {metrics.avg_time_to_close_days:.0f} days.",
                    actionable_recommendation="Set up automated follow-ups at each deal stage.",
                    priority=1,
                )
            )

        if metrics.overall_conversion_rate < 10 and metrics.total_leads > 10:
            insights.append(
                CoachingInsight(
                    category="improvement",
                    title="Improve Conversion Rate",
                    description=f"Your conversion rate is {metrics.overall_conversion_rate:.1f}%.",
                    actionable_recommendation="Focus on leads with scores above 70 and follow up within 24 hours.",
                    priority=1,
                )
            )

        if metrics.fell_through_deals > metrics.closed_deals:
            insights.append(
                CoachingInsight(
                    category="improvement",
                    title="Reduce Deal Fall-Through",
                    description=f"{metrics.fell_through_deals} deals fell through vs {metrics.closed_deals} closed.",
                    actionable_recommendation="Review lost deals to identify common patterns.",
                    priority=2,
                )
            )

        # Opportunity insights
        if metrics.high_value_leads > 0 and metrics.high_value_leads > metrics.active_leads * 0.3:
            insights.append(
                CoachingInsight(
                    category="opportunity",
                    title="High-Value Leads Ready",
                    description=f"You have {metrics.high_value_leads} high-value leads (score >= 70).",
                    actionable_recommendation="Prioritize personal outreach to these leads this week.",
                    priority=1,
                )
            )

        if metrics.pending_commission > 0:
            insights.append(
                CoachingInsight(
                    category="opportunity",
                    title="Pending Commission",
                    description=f"You have €{metrics.pending_commission:,.0f} in pending commissions.",
                    actionable_recommendation="Follow up on deals awaiting commission approval.",
                    priority=2,
                )
            )

        if metrics.new_leads_week > 5:
            insights.append(
                CoachingInsight(
                    category="opportunity",
                    title="Strong Lead Inflow",
                    description=f"You received {metrics.new_leads_week} new leads this week.",
                    actionable_recommendation="Ensure all new leads receive initial contact within 1 hour.",
                    priority=2,
                )
            )

        # Sort by priority
        insights.sort(key=lambda x: x.priority)

        return insights
