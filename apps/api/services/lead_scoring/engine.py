"""
The behavioural lead scoring engine.

Pure calculation over the signals a lead produced: search activity,
engagement and intent, each scored 0-100 and combined into a weighted
total with an explainable breakdown.
"""

import logging
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Lead
from db.repositories import (
    LeadInteractionRepository,
    LeadRepository,
    LeadScoreRepository,
)

from .models import ScoreBreakdown, ScoringFactors

# The log records keep the name the module had before the split, so an
# operator's filter on "services.lead_scoring" still catches them.
logger = logging.getLogger("services.lead_scoring")

# Scoring weights (can be tuned based on historical conversion data)
SCORING_WEIGHTS = {
    "search_activity": 0.25,  # 25% weight
    "engagement": 0.35,  # 35% weight
    "intent": 0.40,  # 40% weight
}

# Model version for tracking scoring algorithm changes
CURRENT_MODEL_VERSION = "1.0.0"


class LeadScoringEngine:
    """Engine for calculating lead scores based on behavioral signals."""

    def __init__(
        self,
        session: AsyncSession,
        lead_repo: Optional[LeadRepository] = None,
        interaction_repo: Optional[LeadInteractionRepository] = None,
        score_repo: Optional[LeadScoreRepository] = None,
    ):
        # The repositories are resolved through the package namespace, so a
        # test that patches `services.lead_scoring.LeadRepository` still
        # reaches this constructor.
        from . import LeadInteractionRepository as _InteractionRepository
        from . import LeadRepository as _LeadRepository
        from . import LeadScoreRepository as _ScoreRepository

        self.session = session
        self.lead_repo = lead_repo or _LeadRepository(session)
        self.interaction_repo = interaction_repo or _InteractionRepository(session)
        self.score_repo = score_repo or _ScoreRepository(session)

    async def calculate_score(self, lead: Lead) -> ScoreBreakdown:
        """Calculate comprehensive lead score with breakdown.

        Args:
            lead: The lead to score

        Returns:
            ScoreBreakdown with total score and component scores
        """
        # Collect interaction statistics
        stats = await self.interaction_repo.get_interaction_stats(lead.id)

        # Build scoring factors from stats
        factors = await self._collect_scoring_factors(lead, stats)

        # Calculate component scores (0-100 each)
        search_score = self._calculate_search_activity_score(factors)
        engagement_score = self._calculate_engagement_score(factors)
        intent_score = self._calculate_intent_score(factors)

        # Calculate weighted total score
        total_score = round(
            search_score * SCORING_WEIGHTS["search_activity"]
            + engagement_score * SCORING_WEIGHTS["engagement"]
            + intent_score * SCORING_WEIGHTS["intent"]
        )

        # Generate recommendations
        recommendations = self._generate_recommendations(factors, total_score)

        return ScoreBreakdown(
            total_score=min(100, max(0, total_score)),
            search_activity_score=search_score,
            engagement_score=engagement_score,
            intent_score=intent_score,
            factors=self._factors_to_dict(factors),
            recommendations=recommendations,
        )

    async def _collect_scoring_factors(self, lead: Lead, stats: dict[str, Any]) -> ScoringFactors:
        """Collect all scoring factors for a lead."""
        type_counts: dict[str, int] = stats.get("type_counts", {})

        # Calculate days since last activity
        last_activity = stats.get("last_activity_at") or lead.last_activity_at
        if last_activity:
            days_since_activity = (datetime.now(UTC) - last_activity).days
        else:
            days_since_activity = 999

        # Calculate days since first seen
        first_activity = stats.get("first_activity_at") or lead.first_seen_at
        if first_activity:
            days_since_first_seen = (datetime.now(UTC) - first_activity).days
        else:
            days_since_first_seen = 0

        return ScoringFactors(
            # Search activity
            search_count=type_counts.get("search", 0),
            saved_search_count=type_counts.get("save_search", 0),
            advanced_filter_count=0,  # Would need to parse metadata
            recent_search_count_7d=type_counts.get("search", 0),  # Simplified
            # Engagement
            property_views=type_counts.get("view", 0),
            favorites_count=type_counts.get("favorite", 0),
            total_time_spent_minutes=stats.get("total_time_spent_seconds", 0) / 60,
            return_visits=min(10, len(set([stats.get("session_id", "default")]))),
            unique_sessions=1,  # Simplified
            # Intent
            inquiries_submitted=type_counts.get("inquiry", 0),
            contact_requests=type_counts.get("contact", 0),
            viewings_scheduled=type_counts.get("schedule_viewing", 0),
            reports_downloaded=type_counts.get("download_report", 0),
            properties_shared=type_counts.get("share", 0),
            # Profile completeness
            has_email=lead.email is not None,
            has_phone=lead.phone is not None,
            has_name=lead.name is not None,
            has_budget=lead.budget_min is not None or lead.budget_max is not None,
            # Recency
            days_since_last_activity=days_since_activity,
            days_since_first_seen=days_since_first_seen,
        )

    def _calculate_search_activity_score(self, factors: ScoringFactors) -> int:
        """Calculate search activity component score (0-100)."""
        score = 0

        # Number of searches (max 25 points)
        # 1-5 searches = 10 points, 6-10 = 15, 11-20 = 20, 20+ = 25
        if factors.search_count >= 20:
            score += 25
        elif factors.search_count >= 11:
            score += 20
        elif factors.search_count >= 6:
            score += 15
        elif factors.search_count >= 1:
            score += 10

        # Saved searches (max 30 points)
        # Each saved search = 10 points, max 3
        score += min(30, factors.saved_search_count * 10)

        # Search recency (max 20 points)
        # Recent searches in last 7 days boost score
        if factors.recent_search_count_7d > 0:
            recency_bonus = min(20, factors.recent_search_count_7d * 5)
            score += recency_bonus

        # Advanced filter usage (max 25 points)
        score += min(25, factors.advanced_filter_count * 5)

        return min(100, score)

    def _calculate_engagement_score(self, factors: ScoringFactors) -> int:
        """Calculate engagement component score (0-100)."""
        score = 0

        # Property views (max 25 points)
        # 1-5 views = 5, 6-15 = 10, 16-30 = 15, 31-50 = 20, 50+ = 25
        if factors.property_views >= 50:
            score += 25
        elif factors.property_views >= 31:
            score += 20
        elif factors.property_views >= 16:
            score += 15
        elif factors.property_views >= 6:
            score += 10
        elif factors.property_views >= 1:
            score += 5

        # Favorites (max 30 points)
        # Each favorite = 6 points, max 5
        score += min(30, factors.favorites_count * 6)

        # Time on site (max 25 points)
        # <5 min = 5, 5-15 = 10, 15-30 = 15, 30-60 = 20, 60+ = 25
        if factors.total_time_spent_minutes >= 60:
            score += 25
        elif factors.total_time_spent_minutes >= 30:
            score += 20
        elif factors.total_time_spent_minutes >= 15:
            score += 15
        elif factors.total_time_spent_minutes >= 5:
            score += 10
        elif factors.total_time_spent_minutes > 0:
            score += 5

        # Return visits (max 20 points)
        # Each return visit = 4 points, max 5
        score += min(20, (factors.return_visits - 1) * 4 if factors.return_visits > 0 else 0)

        return min(100, score)

    def _calculate_intent_score(self, factors: ScoringFactors) -> int:
        """Calculate intent component score (0-100)."""
        score = 0

        # Inquiry submitted (40 points each, max 40)
        if factors.inquiries_submitted >= 1:
            score += 40

        # Contact request (30 points each, max 30)
        if factors.contact_requests >= 1:
            score += 30

        # Viewing scheduled (50 points, max 50 - overrides other intent)
        if factors.viewings_scheduled >= 1:
            score = max(score, 80)  # At least 80 if viewing scheduled

        # Reports downloaded (5 points each, max 15)
        score += min(15, factors.reports_downloaded * 5)

        # Properties shared (3 points each, max 9)
        score += min(9, factors.properties_shared * 3)

        # Profile completeness (max 10 points)
        completeness_score = 0
        if factors.has_email:
            completeness_score += 3
        if factors.has_phone:
            completeness_score += 3
        if factors.has_name:
            completeness_score += 2
        if factors.has_budget:
            completeness_score += 2
        score += completeness_score

        # Recency penalty (reduce score if inactive)
        if factors.days_since_last_activity > 30:
            score = int(score * 0.5)  # 50% penalty if inactive > 30 days
        elif factors.days_since_last_activity > 14:
            score = int(score * 0.75)  # 25% penalty if inactive > 14 days

        return min(100, score)

    def _generate_recommendations(self, factors: ScoringFactors, total_score: int) -> list[str]:
        """Generate actionable recommendations based on lead behavior."""
        recommendations = []

        # High-intent recommendations
        if factors.inquiries_submitted > 0:
            recommendations.append("Lead has submitted inquiry - prioritize follow-up")
        if factors.viewings_scheduled > 0:
            recommendations.append("Lead has scheduled viewing - ensure agent is prepared")
        if factors.contact_requests > 0:
            recommendations.append("Lead requested contact - respond within 24 hours")

        # Engagement recommendations
        if factors.favorites_count >= 3 and factors.inquiries_submitted == 0:
            recommendations.append(
                "Lead has multiple favorites but no inquiry - consider proactive outreach"
            )
        if factors.property_views >= 20 and factors.inquiries_submitted == 0:
            recommendations.append("High browsing activity without inquiry - may need assistance")

        # Profile recommendations
        if not factors.has_email and factors.property_views >= 5:
            recommendations.append(
                "Anonymous lead with high activity - consider capturing contact info"
            )
        if not factors.has_phone and factors.inquiries_submitted > 0:
            recommendations.append("Lead inquired without phone - request for faster response")

        # Search behavior recommendations
        if factors.saved_search_count > 0:
            recommendations.append(
                f"Lead has {factors.saved_search_count} saved search(es) - share new matching properties"
            )

        # Recency recommendations
        if factors.days_since_last_activity > 7 and total_score >= 50:
            recommendations.append("Previously active lead - consider re-engagement campaign")

        # Score-based recommendations
        if total_score >= 80:
            recommendations.append("High-value lead - assign to senior agent")
        elif total_score >= 60:
            recommendations.append("Warm lead - qualify budget and timeline")

        return recommendations[:5]  # Limit to top 5 recommendations

    def _factors_to_dict(self, factors: ScoringFactors) -> dict[str, Any]:
        """Convert scoring factors to dictionary for storage."""
        return {
            "search_count": factors.search_count,
            "saved_search_count": factors.saved_search_count,
            "property_views": factors.property_views,
            "favorites_count": factors.favorites_count,
            "total_time_minutes": round(factors.total_time_spent_minutes, 1),
            "return_visits": factors.return_visits,
            "inquiries": factors.inquiries_submitted,
            "contact_requests": factors.contact_requests,
            "viewings_scheduled": factors.viewings_scheduled,
            "has_email": factors.has_email,
            "has_phone": factors.has_phone,
            "has_name": factors.has_name,
            "days_since_activity": factors.days_since_last_activity,
        }
