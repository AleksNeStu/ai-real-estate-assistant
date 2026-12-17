"""
Deciding what a query is and where it goes.

The legacy intent mapping, the complexity level, the tools the query needs
and the processing strategy are the part of the classifier that decides
WHAT TO DO with the query once the score says what it is.
"""

import re
from typing import Any, Dict, List

from .base import QueryAnalyzerBase
from .taxonomy import Complexity, ProcessingStrategy, QueryIntent, RoutingThresholds, Tool


class QueryRoutingMixin(QueryAnalyzerBase):
    """
    The routing half of the analyzer: legacy intent mapping, complexity,
    tool selection, processing strategy and the requirement flags.
    """

    def _to_legacy_intent(
        self,
        intent: QueryIntent,
        filters: Dict[str, Any] | None = None,
        modifiers: Dict[str, bool] | None = None,
    ) -> QueryIntent:
        """Map new intent to legacy intent for backward compatibility."""
        # Check modifiers FIRST - they override intent classification
        if modifiers and modifiers.get("is_recommendation"):
            return QueryIntent.RECOMMENDATION

        # If intent is already a legacy one, return as-is
        legacy_intents = {
            QueryIntent.SIMPLE_RETRIEVAL,
            QueryIntent.FILTERED_SEARCH,
            QueryIntent.COMPARISON,
            QueryIntent.ANALYSIS,
            QueryIntent.CALCULATION,
            QueryIntent.RECOMMENDATION,
            QueryIntent.CONVERSATION,
            QueryIntent.GENERAL_QUESTION,
        }
        if intent in legacy_intents:
            return intent

        # Map new intents to legacy with context
        if intent == QueryIntent.PROPERTY_SEARCH:
            # Only certain filters make it FILTERED_SEARCH
            # Location alone is still simple retrieval
            filter_keys = set(filters.keys()) if filters else set()
            # These filters make it a "filtered search"
            complex_filters = {
                "min_price",
                "max_price",
                "rooms",
                "has_parking",
                "has_garden",
                "has_pool",
                "is_furnished",
                "has_elevator",
                "energy_ratings",
                "must_have_parking",
                "must_have_elevator",
            }
            if filter_keys & complex_filters:
                return QueryIntent.FILTERED_SEARCH
            return QueryIntent.SIMPLE_RETRIEVAL

        if intent == QueryIntent.DOCUMENT_QA:
            return QueryIntent.CONVERSATION

        mapping = {
            QueryIntent.MARKET_ANALYSIS: QueryIntent.ANALYSIS,
            QueryIntent.MORTGAGE: QueryIntent.CALCULATION,
            QueryIntent.LOCATION: QueryIntent.GENERAL_QUESTION,
            QueryIntent.GENERAL: QueryIntent.GENERAL_QUESTION,
        }
        return mapping.get(intent, QueryIntent.GENERAL_QUESTION)

    def _determine_processing_strategy(
        self,
        confidence: float,
        secondary_intents: List[QueryIntent],
        complexity: Complexity,
    ) -> ProcessingStrategy:
        """Determine the processing strategy based on confidence and intents."""
        if confidence < RoutingThresholds.LOW_CONFIDENCE:
            return ProcessingStrategy.CLARIFICATION

        if len(secondary_intents) == 0:
            return ProcessingStrategy.SINGLE_ROUTE

        if len(secondary_intents) >= 2 or complexity == Complexity.COMPLEX:
            return ProcessingStrategy.SEQUENTIAL

        return ProcessingStrategy.HYBRID

    def _determine_complexity_enhanced(
        self,
        query_lower: str,
        primary_intent: QueryIntent,
        secondary_intents: List[QueryIntent],
        filters: Dict[str, Any],
    ) -> Complexity:
        """Determine query complexity level (enhanced version)."""

        # Complex intents
        if primary_intent in [
            QueryIntent.MARKET_ANALYSIS,
            QueryIntent.COMPARISON,
            QueryIntent.MORTGAGE,
        ]:
            return Complexity.COMPLEX

        # Multi-intent queries are at least medium
        if len(secondary_intents) >= 2:
            return Complexity.COMPLEX
        if len(secondary_intents) == 1:
            return Complexity.MEDIUM

        # Multiple filters = medium complexity
        if len(filters) >= 3:
            return Complexity.MEDIUM

        # Recommendation needs reasoning
        if "is_recommendation" in query_lower or any(
            kw in query_lower for kw in self.RECOMMENDATION_KEYWORDS[:5]
        ):
            return Complexity.COMPLEX

        # Questions requiring explanation
        question_patterns = [r"\bwhy\b", r"\bhow\b", r"\bexplain\b", r"\bwhat is\b"]
        if any(re.search(pattern, query_lower) for pattern in question_patterns):
            return Complexity.MEDIUM

        return Complexity.SIMPLE

    def _determine_tools_enhanced(
        self,
        primary_intent: QueryIntent,
        secondary_intents: List[QueryIntent],
        complexity: Complexity,
        query_lower: str,
    ) -> List[Tool]:
        """Determine which tools are needed (enhanced version)."""
        tools = []

        # Property search needs RAG
        if primary_intent == QueryIntent.PROPERTY_SEARCH:
            tools.append(Tool.RAG_RETRIEVAL)

        # Comparison tool
        if primary_intent == QueryIntent.COMPARISON or QueryIntent.COMPARISON in secondary_intents:
            tools.extend([Tool.RAG_RETRIEVAL, Tool.COMPARATOR])

        # Mortgage calculation
        if primary_intent == QueryIntent.MORTGAGE or QueryIntent.MORTGAGE in secondary_intents:
            tools.append(Tool.MORTGAGE_CALC)

        # Market analysis
        if primary_intent == QueryIntent.MARKET_ANALYSIS:
            tools.extend([Tool.RAG_RETRIEVAL, Tool.PYTHON_CODE])

        # Location queries need RAG
        if primary_intent == QueryIntent.LOCATION:
            tools.append(Tool.RAG_RETRIEVAL)

        # Document QA needs RAG
        if primary_intent == QueryIntent.DOCUMENT_QA:
            tools.append(Tool.RAG_RETRIEVAL)

        # Web search for external data
        if self._requires_external_data(query_lower):
            tools.append(Tool.WEB_SEARCH)

        # Default to RAG if no tools determined
        if not tools:
            tools.append(Tool.RAG_RETRIEVAL)

        # Remove duplicates while preserving order
        seen = set()
        unique_tools = []
        for tool in tools:
            if tool not in seen:
                seen.add(tool)
                unique_tools.append(tool)

        return unique_tools

    def _determine_complexity(
        self, query_lower: str, intent: QueryIntent, filters: Dict[str, Any]
    ) -> Complexity:
        """Determine query complexity level."""

        # Complex intents
        if intent in [QueryIntent.ANALYSIS, QueryIntent.COMPARISON, QueryIntent.CALCULATION]:
            return Complexity.COMPLEX

        # Multiple filters = medium complexity
        if len(filters) >= 3:
            return Complexity.MEDIUM

        # Recommendation needs reasoning
        if intent == QueryIntent.RECOMMENDATION:
            return Complexity.COMPLEX

        # Questions requiring explanation (use word boundaries to avoid false matches like "show" matching "how")
        question_patterns = [r"\bwhy\b", r"\bhow\b", r"\bexplain\b", r"\bwhat is\b"]
        if any(re.search(pattern, query_lower) for pattern in question_patterns):
            return Complexity.MEDIUM

        # Simple retrieval
        return Complexity.SIMPLE

    def _determine_tools(
        self, intent: QueryIntent, complexity: Complexity, query_lower: str
    ) -> List[Tool]:
        """Determine which tools are needed."""
        tools = []

        # RAG is almost always needed
        if intent in [
            QueryIntent.SIMPLE_RETRIEVAL,
            QueryIntent.FILTERED_SEARCH,
            QueryIntent.CONVERSATION,
            QueryIntent.RECOMMENDATION,
        ]:
            tools.append(Tool.RAG_RETRIEVAL)

        # Comparison tool
        if intent == QueryIntent.COMPARISON:
            tools.extend([Tool.RAG_RETRIEVAL, Tool.COMPARATOR])

        # Calculation tools
        if intent == QueryIntent.CALCULATION:
            if "mortgage" in query_lower:
                tools.append(Tool.MORTGAGE_CALC)
            else:
                tools.append(Tool.CALCULATOR)

        # Analysis requires Python code execution
        if intent == QueryIntent.ANALYSIS:
            tools.extend([Tool.RAG_RETRIEVAL, Tool.PYTHON_CODE])

        # Web search for external data
        if any(
            kw in query_lower
            for kw in [
                "current",
                "currently",
                "latest",
                "market",
                "today",
                "news",
                "right now",
                "at the moment",
                "сейчас",
                "сегодня",
                "прямо сейчас",
                "актуал",
                "новост",
                "текущ",
                "рынок",
                "ставк",
            ]
        ):
            tools.append(Tool.WEB_SEARCH)

        # Default to RAG if no tools determined
        if not tools:
            tools.append(Tool.RAG_RETRIEVAL)

        return tools

    def _requires_computation(self, query_lower: str, intent: QueryIntent) -> bool:
        """Check if query requires numerical computation."""
        # Check for computation-heavy intents (both new and legacy)
        computation_intents = [
            QueryIntent.CALCULATION,
            QueryIntent.ANALYSIS,
            QueryIntent.MORTGAGE,
            QueryIntent.MARKET_ANALYSIS,
        ]
        return intent in computation_intents or any(
            word in query_lower
            for word in [
                "average",
                "mean",
                "sum",
                "total",
                "calculate",
                "compute",
                "percentage",
                "ratio",
            ]
        )

    def _requires_external_data(self, query_lower: str) -> bool:
        """Check if query needs external/current data."""
        return any(
            word in query_lower
            for word in [
                "current",
                "currently",
                "latest",
                "recent",
                "today",
                "market rate",
                "interest rate",
                "news",
                "right now",
                "at the moment",
                "сейчас",
                "сегодня",
                "прямо сейчас",
                "последн",
                "актуал",
                "новост",
                "текущ",
                "рынок",
                "ставк",
            ]
        )

    def _generate_reasoning(
        self, intent: QueryIntent, complexity: Complexity, tools: List[Tool]
    ) -> str:
        """Generate human-readable reasoning for the classification."""
        reasoning_parts = [
            f"Classified as {intent.value}",
            f"Complexity: {complexity.value}",
        ]

        if len(tools) > 0:
            tool_names = [t.value for t in tools]
            reasoning_parts.append(f"Tools: {', '.join(tool_names)}")

        return ". ".join(reasoning_parts)

    def _generate_reasoning_enhanced(
        self,
        primary_intent: QueryIntent,
        legacy_intent: QueryIntent,
        secondary_intents: List[QueryIntent],
        complexity: Complexity,
        tools: List[Tool],
        confidence: float,
    ) -> str:
        """Generate human-readable reasoning for the enhanced classification."""
        reasoning_parts = [
            f"Classified as {legacy_intent.value}",
            f"Complexity: {complexity.value}",
            f"Confidence: {confidence:.0%}",
        ]

        if secondary_intents:
            secondary_names = [i.value for i in secondary_intents]
            reasoning_parts.append(f"Secondary intents: {', '.join(secondary_names)}")

        if tools:
            tool_names = [t.value for t in tools]
            reasoning_parts.append(f"Tools: {', '.join(tool_names)}")

        return ". ".join(reasoning_parts)
