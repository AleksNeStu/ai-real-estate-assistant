"""
The high-level lead scoring service.

Persists what the engine calculates: the score row, the denormalised score
on the lead, and the aggregates the dashboard reads.
"""

import logging
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from core.security_utils import sanitize_for_log
from db.models import LeadScore

from .engine import CURRENT_MODEL_VERSION, SCORING_WEIGHTS

logger = logging.getLogger(__name__)


class LeadScoringService:
    """High-level service for lead scoring operations."""

    def __init__(self, session: AsyncSession):
        # The repositories and the engine are resolved through the package
        # namespace, so a test that patches `services.lead_scoring.LeadRepository`
        # (or `services.lead_scoring.LeadScoringEngine`) still reaches here.
        from . import AgentAssignmentRepository as _AssignmentRepository
        from . import LeadInteractionRepository as _InteractionRepository
        from . import LeadRepository as _LeadRepository
        from . import LeadScoreRepository as _ScoreRepository
        from . import LeadScoringEngine as _Engine

        self.session = session
        self.lead_repo = _LeadRepository(session)
        self.interaction_repo = _InteractionRepository(session)
        self.score_repo = _ScoreRepository(session)
        self.assignment_repo = _AssignmentRepository(session)
        self.engine = _Engine(session, self.lead_repo, self.interaction_repo, self.score_repo)

    async def score_lead(self, lead_id: str) -> Optional[LeadScore]:
        """Calculate and store score for a single lead.

        Args:
            lead_id: ID of the lead to score

        Returns:
            The created LeadScore record, or None if lead not found
        """
        lead = await self.lead_repo.get_by_id(lead_id)
        if not lead:
            logger.warning("Lead not found: %s", sanitize_for_log(lead_id))
            return None

        # Calculate score breakdown
        breakdown = await self.engine.calculate_score(lead)

        # Store score in database
        score_record = await self.score_repo.create(
            lead_id=lead.id,
            total_score=breakdown.total_score,
            search_activity_score=breakdown.search_activity_score,
            engagement_score=breakdown.engagement_score,
            intent_score=breakdown.intent_score,
            score_factors=breakdown.factors,
            recommendations=breakdown.recommendations,
            model_version=CURRENT_MODEL_VERSION,
        )

        # Update lead's denormalized current score
        await self.lead_repo.update_score(lead, breakdown.total_score)

        logger.info(
            "Scored lead %s: %s (search=%s, engagement=%s, intent=%s)",
            sanitize_for_log(lead_id),
            sanitize_for_log(breakdown.total_score),
            sanitize_for_log(breakdown.search_activity_score),
            sanitize_for_log(breakdown.engagement_score),
            sanitize_for_log(breakdown.intent_score),
        )

        return score_record

    async def recalculate_all_scores(
        self,
        lead_ids: Optional[list[str]] = None,
        max_age_hours: int = 24,
        force: bool = False,
    ) -> dict[str, Any]:
        """Recalculate scores for multiple leads.

        Args:
            lead_ids: Specific lead IDs to recalculate, or None for all needing update
            max_age_hours: Only recalculate if score is older than this (unless force)
            force: Force recalculation regardless of age

        Returns:
            Dict with recalculation results
        """
        results: dict[str, Any] = {
            "recalculated": 0,
            "failed": 0,
            "skipped": 0,
            "errors": [],
        }

        if lead_ids is None:
            # Get leads needing recalculation
            lead_ids = await self.score_repo.get_leads_needing_recalc(
                max_age_hours=max_age_hours if not force else 0,
                limit=1000,
            )

        for lead_id in lead_ids:
            try:
                score = await self.score_lead(lead_id)
                if score:
                    results["recalculated"] += 1
                else:
                    results["skipped"] += 1
            except Exception as e:
                logger.error(
                    "Failed to score lead %s: %s", sanitize_for_log(lead_id), sanitize_for_log(e)
                )
                results["failed"] += 1
                results["errors"].append(f"{lead_id}: {str(e)}")

        return results

    async def get_lead_score_breakdown(self, lead_id: str) -> Optional[dict[str, Any]]:
        """Get detailed score breakdown for a lead.

        Args:
            lead_id: Lead ID

        Returns:
            Dict with score breakdown and history, or None if not found
        """
        lead = await self.lead_repo.get_by_id(lead_id)
        if not lead:
            return None

        # Get latest score
        latest_score = await self.score_repo.get_latest_for_lead(lead_id)

        # Get score history
        history = await self.score_repo.get_history_for_lead(lead_id, limit=30)

        # Get interaction stats
        stats = await self.interaction_repo.get_interaction_stats(lead_id)

        return {
            "lead_id": lead_id,
            "current_score": lead.current_score,
            "latest_score": {
                "total_score": latest_score.total_score,
                "search_activity_score": latest_score.search_activity_score,
                "engagement_score": latest_score.engagement_score,
                "intent_score": latest_score.intent_score,
                "score_factors": latest_score.score_factors,
                "recommendations": latest_score.recommendations,
                "calculated_at": latest_score.calculated_at.isoformat(),
                "model_version": latest_score.model_version,
            }
            if latest_score
            else None,
            "score_history": [
                {
                    "total_score": s.total_score,
                    "calculated_at": s.calculated_at.isoformat(),
                }
                for s in history
            ],
            "interaction_stats": stats,
        }

    async def get_high_value_leads(
        self,
        threshold: int = 70,
        limit: int = 100,
        assigned_to_agent: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Get leads with scores above threshold.

        Args:
            threshold: Minimum score threshold
            limit: Maximum number of leads to return
            assigned_to_agent: Filter by assigned agent

        Returns:
            List of high-value leads with scores
        """
        leads = await self.lead_repo.get_list(
            agent_id=assigned_to_agent,
            score_min=threshold,
            limit=limit,
            sort_by="score",
            sort_order="desc",
        )

        result = []
        for lead in leads:
            latest_score = await self.score_repo.get_latest_for_lead(lead.id)
            result.append(
                {
                    "id": lead.id,
                    "visitor_id": lead.visitor_id,
                    "user_id": lead.user_id,
                    "email": lead.email,
                    "phone": lead.phone,
                    "name": lead.name,
                    "budget_min": lead.budget_min,
                    "budget_max": lead.budget_max,
                    "preferred_locations": lead.preferred_locations,
                    "status": lead.status,
                    "source": lead.source,
                    "current_score": lead.current_score,
                    "first_seen_at": lead.first_seen_at.isoformat(),
                    "last_activity_at": lead.last_activity_at.isoformat(),
                    "created_at": lead.created_at.isoformat(),
                    "updated_at": lead.updated_at.isoformat(),
                    "consent_given": lead.consent_given,
                    "consent_at": lead.consent_at.isoformat() if lead.consent_at else None,
                    # assigned_agent_id / assigned_agent_name are
                    # computed via users JOIN in the regular /leads
                    # endpoint, not stored on the Lead model.
                    "assigned_agent_id": None,
                    "assigned_agent_name": None,
                    "latest_score": None,
                    "interaction_count": 0,
                    "recommendations": latest_score.recommendations if latest_score else [],
                }
            )

        return result

    async def get_scoring_statistics(self) -> dict[str, Any]:
        """Get overall scoring statistics.

        Returns:
            Dict with scoring statistics. Includes all fields the
            frontend ScoringStatistics type expects
            (apps/web/src/lib/types/leads.ts): total_leads,
            high_value_leads, avg_score, conversion_rate,
            converted_leads, new_leads_24h, score_distribution,
            scores_calculated_today, model_version, weights.
        """
        from datetime import datetime, timedelta, timezone

        # Get total leads
        total_leads = await self.lead_repo.count()

        # Get leads by score ranges
        high_value = await self.lead_repo.count(score_min=80)
        medium_value = await self.lead_repo.count(score_min=50, score_max=79)
        low_value = await self.lead_repo.count(score_max=49)

        # Get scores calculated today
        scores_today = await self.score_repo.count_scores_today()

        # Compute avg_score and counts the previous response omitted.
        # Frontend ScoringStatistics requires these fields populated
        # or the page crashes with "Cannot read properties of undefined
        # (reading 'toFixed')" on .avg_score.toFixed(1) / .conversion_rate.toFixed(1).
        leads = await self.lead_repo.get_list(limit=10000)
        if leads:
            avg_score = round(sum(lead.current_score for lead in leads) / len(leads), 2)
        else:
            avg_score = 0.0

        converted_leads = sum(1 for lead in leads if lead.status == "converted")
        conversion_rate = round(converted_leads / total_leads * 100, 2) if total_leads else 0.0

        # Use a timezone-naive cutoff to match the naive datetimes
        # stored in SQLite (DB columns are DateTime without timezone).
        cutoff_24h = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=24)
        new_leads_24h = len(
            [lead for lead in leads if lead.created_at and lead.created_at >= cutoff_24h]
        )

        return {
            "total_leads": total_leads,
            "high_value_leads": high_value,
            "avg_score": avg_score,
            "conversion_rate": conversion_rate,
            "converted_leads": converted_leads,
            "new_leads_24h": new_leads_24h,
            "score_distribution": {
                "high_80_100": high_value,
                "medium_50_79": medium_value,
                "low_0_49": low_value,
            },
            "scores_calculated_today": scores_today,
            "model_version": CURRENT_MODEL_VERSION,
            "weights": SCORING_WEIGHTS,
        }
