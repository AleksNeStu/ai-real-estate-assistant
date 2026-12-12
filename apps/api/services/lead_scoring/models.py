"""
The data structures the lead scoring services exchange.

Two families live here:
- the behavioural signals and the score breakdown of the behavioural engine
- the structured input and the composite result of the prioritised scoring
"""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ScoringFactors:
    """Raw scoring factors collected from lead interactions."""

    # Search activity
    search_count: int = 0
    saved_search_count: int = 0
    advanced_filter_count: int = 0
    recent_search_count_7d: int = 0

    # Engagement
    property_views: int = 0
    favorites_count: int = 0
    total_time_spent_minutes: float = 0.0
    return_visits: int = 0
    unique_sessions: int = 0

    # Intent
    inquiries_submitted: int = 0
    contact_requests: int = 0
    viewings_scheduled: int = 0
    reports_downloaded: int = 0
    properties_shared: int = 0

    # Profile completeness
    has_email: bool = False
    has_phone: bool = False
    has_name: bool = False
    has_budget: bool = False

    # Recency
    days_since_last_activity: int = 999
    days_since_first_seen: int = 0


@dataclass
class ScoreBreakdown:
    """Breakdown of the calculated score."""

    total_score: int
    search_activity_score: int
    engagement_score: int
    intent_score: int
    factors: dict[str, Any]
    recommendations: list[str]


@dataclass
class LeadScoringInput:
    """Input data for scoring a lead by budget fit, urgency, and engagement."""

    # Budget range
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None

    # Target property price range (from search/market)
    target_price_min: Optional[float] = None
    target_price_max: Optional[float] = None

    # Engagement signals
    searches: int = 0
    property_views: int = 0
    favorites: int = 0
    inquiries: int = 0
    contact_requests: int = 0

    # Urgency / timeline
    desired_move_date: Optional[str] = None  # ISO date or "asap", "1-3 months", etc.
    days_since_first_seen: int = 0
    days_since_last_activity: int = 999

    # Profile completeness
    has_email: bool = False
    has_phone: bool = False
    has_name: bool = False

    # Source quality
    source: Optional[str] = None  # organic, referral, ads, direct

    # Additional context
    agent_id: Optional[str] = None
    property_id: Optional[str] = None


@dataclass
class PrioritizedScoreResult:
    """Result of prioritized lead scoring."""

    score: float  # 0-100 composite
    budget_fit: float  # 0-100
    urgency: float  # 0-100
    engagement: float  # 0-100
    factors: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)

    @property
    def priority_tier(self) -> str:
        """Classify lead into priority tier."""
        if self.score >= 80:
            return "hot"
        if self.score >= 60:
            return "warm"
        if self.score >= 40:
            return "cool"
        return "cold"
