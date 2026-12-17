"""
The query analyzer itself.

The class that puts the vocabulary, the scoring, the routing, the filters
and the conversation context together and answers one question: what is
this query, and what should happen to it.
"""

from .context import QueryContextMixin
from .filters import QueryFilterMixin
from .keywords import QueryKeywordMixin
from .routing import QueryRoutingMixin
from .scoring import QueryScoringMixin
from .taxonomy import (
    QueryAnalysis,
    QueryIntent,
)


class QueryAnalyzer(
    QueryKeywordMixin,
    QueryScoringMixin,
    QueryRoutingMixin,
    QueryFilterMixin,
    QueryContextMixin,
):
    """
    Analyzer for classifying queries and determining optimal processing strategy.

    This uses pattern matching and heuristics to classify queries without
    requiring an LLM call (fast and cost-effective).

    Enhanced with:
    - Confidence scoring based on keyword overlap and ambiguity
    - Multi-intent detection for complex queries
    - Intent modifiers for nuanced classification
    """

    def analyze(self, query: str) -> QueryAnalysis:
        """
        Analyze a query and return enhanced classification.

        Enhanced features:
        - Confidence scoring based on keyword overlap and ambiguity
        - Multi-intent detection for complex queries
        - Intent modifiers for nuanced classification

        Args:
            query: User query string

        Returns:
            QueryAnalysis with intent, complexity, tools, confidence, and modifiers
        """
        query_lower = query.lower()

        # Detect language
        language = self._detect_language(query_lower)

        # Detect multi-intent with scores
        intent_scores, matched_keywords = self._score_all_intents(query_lower)

        # Get primary and secondary intents
        primary_intent, secondary_intents, intent_weights = self._get_multi_intent(intent_scores)

        # Extract filters (needed for legacy intent mapping)
        filters = self._extract_filters(query)

        # Extract intent modifiers (needed for legacy intent mapping)
        modifiers = self._extract_modifiers(query_lower)

        # For backward compatibility, map to legacy intent
        legacy_intent = self._to_legacy_intent(primary_intent, filters, modifiers)

        # Detect ambiguity signals
        ambiguity_signals = self._detect_ambiguity(
            query_lower, intent_scores, matched_keywords, primary_intent
        )

        # Calculate confidence
        confidence = self._calculate_confidence(
            query_lower,
            primary_intent,
            matched_keywords.get(primary_intent, []),
            intent_scores.get(primary_intent, 0.0),
            ambiguity_signals,
        )

        # Determine complexity
        complexity = self._determine_complexity_enhanced(
            query_lower, primary_intent, secondary_intents, filters
        )

        # Determine required tools
        tools = self._determine_tools_enhanced(
            primary_intent, secondary_intents, complexity, query_lower
        )

        # Determine processing strategy
        processing_strategy = self._determine_processing_strategy(
            confidence, secondary_intents, complexity
        )

        # Check for special requirements
        requires_computation = self._requires_computation(query_lower, primary_intent)
        requires_comparison = primary_intent == QueryIntent.COMPARISON
        requires_external_data = self._requires_external_data(query_lower)

        # Build enhanced analysis
        analysis = QueryAnalysis(
            query=query,
            intent=legacy_intent,  # Backward compatible
            complexity=complexity,
            requires_computation=requires_computation,
            requires_comparison=requires_comparison,
            requires_external_data=requires_external_data,
            tools_needed=tools,
            extracted_filters=filters,
            confidence=confidence,
            reasoning=self._generate_reasoning_enhanced(
                primary_intent,
                legacy_intent,
                secondary_intents,
                complexity,
                tools,
                confidence,
            ),
            # New enhanced fields
            primary_intent=primary_intent,
            secondary_intents=secondary_intents,
            intent_weights=intent_weights,
            modifiers=modifiers,
            processing_strategy=processing_strategy,
            language_detected=language,
            ambiguity_signals=ambiguity_signals,
        )

        return analysis


# Singleton instance
_analyzer = None


def get_query_analyzer() -> QueryAnalyzer:
    """Get or create query analyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = QueryAnalyzer()
    return _analyzer


def analyze_query(query: str) -> QueryAnalysis:
    """
    Convenience function to analyze a query.

    Args:
        query: User query string

    Returns:
        QueryAnalysis result
    """
    analyzer = get_query_analyzer()
    return analyzer.analyze(query)
