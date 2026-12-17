"""
Scoring a query against the intents.

The language check, the per-intent keyword scoring, the multi-intent
selection, the ambiguity signals and the confidence score are the part of
the classifier that decides HOW SURE it is.
"""

import re
from typing import Dict, List

from .base import QueryAnalyzerBase
from .keywords import _word_match
from .taxonomy import QueryIntent


class QueryScoringMixin(QueryAnalyzerBase):
    """
    The scoring half of the analyzer: language, intent scores, ambiguity,
    confidence and the modifier flags.
    """

    def _detect_language(self, query_lower: str) -> str:
        """Detect the language of the query (en, ru, tr)."""
        # Cyrillic characters indicate Russian
        if any("\u0400" <= c <= "\u04ff" for c in query_lower):
            return "ru"
        # Turkish-specific characters
        if any(c in "çğıöşü" for c in query_lower):
            return "tr"
        return "en"

    def _score_all_intents(
        self, query_lower: str
    ) -> tuple[Dict[QueryIntent, float], Dict[QueryIntent, List[str]]]:
        """
        Score all intents based on keyword matching.

        Uses priority weighting: specific intents (COMPARISON, MORTGAGE, etc.)
        get higher base scores than generic intents (PROPERTY_SEARCH).

        Returns:
            Tuple of (intent_scores, matched_keywords_by_intent)
        """
        intent_keyword_map = {
            QueryIntent.PROPERTY_SEARCH: self.PROPERTY_SEARCH_KEYWORDS,
            QueryIntent.COMPARISON: self.COMPARISON_KEYWORDS,
            QueryIntent.MORTGAGE: self.MORTGAGE_KEYWORDS,
            QueryIntent.MARKET_ANALYSIS: self.MARKET_ANALYSIS_KEYWORDS,
            QueryIntent.LOCATION: self.LOCATION_KEYWORDS,
            QueryIntent.DOCUMENT_QA: self.DOCUMENT_QA_KEYWORDS,
        }

        # Priority boost for specific intents (higher = more specific)
        intent_priority = {
            QueryIntent.COMPARISON: 2.0,  # Most specific
            QueryIntent.MORTGAGE: 1.8,
            QueryIntent.MARKET_ANALYSIS: 1.6,
            QueryIntent.DOCUMENT_QA: 1.4,
            QueryIntent.LOCATION: 1.2,
            QueryIntent.PROPERTY_SEARCH: 1.0,  # Least specific (fallback)
        }

        scores: Dict[QueryIntent, float] = {}
        matched: Dict[QueryIntent, List[str]] = {}

        for intent, keywords in intent_keyword_map.items():
            matches = [kw for kw in keywords if _word_match(kw, query_lower)]
            if matches:
                # Score based on number of matches and keyword specificity
                # Longer keywords get more weight (more specific)
                total_weight = sum(len(kw.split()) for kw in matches)
                max_possible = sum(len(kw.split()) for kw in keywords[:20])
                base_score = min(total_weight / max(max_possible, 1), 1.0)

                # Apply priority boost
                priority = intent_priority.get(intent, 1.0)
                scores[intent] = base_score * priority
                matched[intent] = matches
            else:
                scores[intent] = 0.0
                matched[intent] = []

        return scores, matched

    def _get_multi_intent(
        self, intent_scores: Dict[QueryIntent, float]
    ) -> tuple[QueryIntent, List[QueryIntent], Dict[str, float]]:
        """
        Determine primary and secondary intents from scores.

        Returns:
            Tuple of (primary_intent, secondary_intents, intent_weights)
        """
        # Sort intents by score
        sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)

        # Filter to non-zero scores
        non_zero = [(intent, score) for intent, score in sorted_intents if score > 0.0]

        if not non_zero:
            return QueryIntent.GENERAL, [], {}

        primary = non_zero[0][0]

        # Secondary intents have score > 0.2 and < primary score
        secondary = [
            intent
            for intent, score in non_zero[1:4]  # Top 3 secondary
            if score > 0.15
        ]

        # Build weights dict (normalized)
        total_score = sum(score for _, score in non_zero[:4]) or 1.0
        weights = {
            intent.value: round(score / total_score, 2)
            for intent, score in non_zero[:4]
            if score > 0.1
        }

        return primary, secondary, weights

    def _detect_ambiguity(
        self,
        query_lower: str,
        intent_scores: Dict[QueryIntent, float],
        matched_keywords: Dict[QueryIntent, List[str]],
        primary_intent: QueryIntent,
    ) -> List[str]:
        """Detect ambiguity signals that reduce classification confidence."""
        signals = []

        # Multiple strong intents (competing classifications)
        strong_intents = [i for i, s in intent_scores.items() if s > 0.3]
        if len(strong_intents) > 1:
            signals.append("multiple_strong_intents")

        # Short query (harder to classify)
        word_count = len(query_lower.split())
        if word_count < 3:
            signals.append("short_query")
        elif word_count < 5:
            signals.append("brief_query")

        # Pronouns without clear referent
        pronoun_patterns = [r"\bit\b", r"\bthis\b", r"\bthat\b", r"\bthe one\b"]
        if any(re.search(p, query_lower) for p in pronoun_patterns):
            # Check if there's context (property-related keywords nearby)
            if primary_intent != QueryIntent.DOCUMENT_QA:
                signals.append("unresolved_pronoun")

        # Negation words
        negation_words = ["not", "don't", "dont", "no", "neither", "nor", "excluding", "without"]
        if any(word in query_lower for word in negation_words):
            signals.append("negation_present")

        # No clear action verb
        action_verbs = (
            self.PROPERTY_SEARCH_KEYWORDS[:15]
            + self.COMPARISON_KEYWORDS[:5]
            + self.MORTGAGE_KEYWORDS[:5]
        )
        if not any(verb in query_lower for verb in action_verbs):
            signals.append("no_action_verb")

        # Low keyword coverage
        primary_matches = len(matched_keywords.get(primary_intent, []))
        if primary_matches == 0:
            signals.append("no_keyword_match")

        return signals

    def _calculate_confidence(
        self,
        query_lower: str,
        intent: QueryIntent,
        matched_keywords: List[str],
        pattern_strength: float,
        ambiguity_signals: List[str],
    ) -> float:
        """
        Calculate confidence score for classification.

        Formula:
            confidence = keyword_score * 0.4 + pattern_score * 0.3 - ambiguity_penalty * 0.3

        Returns:
            Float between 0.0 and 1.0
        """
        # Keyword overlap score
        keyword_count = len(matched_keywords)
        keyword_score = min(keyword_count / 3.0, 1.0)  # Cap at 3 keywords

        # Pattern strength (from scoring)
        pattern_score = pattern_strength

        # Ambiguity penalty
        ambiguity_penalty = len(ambiguity_signals) * 0.15

        # Calculate final confidence
        confidence = (
            keyword_score * 0.4
            + pattern_score * 0.3
            + 0.3  # Base confidence for reaching classification
            - ambiguity_penalty
        )

        return max(0.0, min(1.0, round(confidence, 2)))

    def _extract_modifiers(self, query_lower: str) -> Dict[str, bool]:
        """Extract intent modifier flags."""
        return {
            "is_recommendation": any(kw in query_lower for kw in self.RECOMMENDATION_KEYWORDS),
            "is_follow_up": any(kw in query_lower for kw in self.DOCUMENT_QA_KEYWORDS),
            "is_urgent": any(kw in query_lower for kw in self.URGENCY_KEYWORDS),
            "requires_visualization": any(kw in query_lower for kw in self.VISUALIZATION_KEYWORDS),
        }
