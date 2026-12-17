"""The structures the agent performance service reports in."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class AgentMetrics:
    """Comprehensive agent performance metrics."""

    # Lead metrics
    total_leads: int = 0
    active_leads: int = 0
    new_leads_week: int = 0
    high_value_leads: int = 0  # Score >= 70

    # Deal metrics
    total_deals: int = 0
    active_deals: int = 0
    closed_deals: int = 0
    fell_through_deals: int = 0

    # Conversion metrics
    lead_to_qualified_rate: float = 0.0  # percentage 0-100
    qualified_to_deal_rate: float = 0.0
    overall_conversion_rate: float = 0.0

    # Time metrics
    avg_time_to_first_contact_hours: Optional[float] = None
    avg_time_to_qualify_days: Optional[float] = None
    avg_time_to_close_days: Optional[float] = None

    # Financial metrics
    total_deal_value: float = 0.0
    avg_deal_value: float = 0.0
    total_commission: float = 0.0
    pending_commission: float = 0.0

    # Strengths analysis
    top_property_types: list[dict[str, Any]] = field(default_factory=list)
    top_locations: list[dict[str, Any]] = field(default_factory=list)
    avg_lead_score: float = 0.0

    # Period comparison
    deals_change_percent: Optional[float] = None
    revenue_change_percent: Optional[float] = None


@dataclass
class TeamComparison:
    """Agent comparison to team averages."""

    agent_id: str
    agent_name: str

    # Rank in team
    rank_by_deals: int = 0
    rank_by_revenue: int = 0
    rank_by_conversion: int = 0
    total_agents: int = 0

    # Comparison to average
    deals_vs_avg_percent: float = 0.0
    revenue_vs_avg_percent: float = 0.0
    conversion_vs_avg_percent: float = 0.0
    time_to_close_vs_avg_percent: float = 0.0

    # Team averages
    team_avg_deals: float = 0.0
    team_avg_revenue: float = 0.0
    team_avg_conversion: float = 0.0
    team_avg_time_to_close_days: float = 0.0


@dataclass
class PerformanceTrend:
    """Performance data point for a time period."""

    period: str
    period_start: datetime
    period_end: datetime
    leads: int = 0
    deals_closed: int = 0
    revenue: float = 0.0
    conversion_rate: float = 0.0
    avg_deal_value: float = 0.0


@dataclass
class CoachingInsight:
    """AI-generated coaching insight for agents."""

    category: str  # strength, improvement, opportunity
    title: str
    description: str
    actionable_recommendation: str
    priority: int  # 1-5, 1 being highest
