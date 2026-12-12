"""
Classifying a query against the conversation it came from.

A query like "tell me more about it" means nothing on its own. The recent
messages say what "it" is, so the context-aware path reads them for the
property references, the places and the prices that were mentioned, and
uses them to settle the pronoun.
"""

import re
from typing import Any, Dict, List, Optional

from .base import QueryAnalyzerBase
from .taxonomy import QueryAnalysis, QueryIntent


class QueryContextMixin(QueryAnalyzerBase):
    """
    The context half of the analyzer: what the conversation before the
    query adds to the classification.
    """

    def analyze_with_context(
        self,
        query: str,
        session_history: Optional[List[Any]] = None,
        max_history_messages: int = 5,
    ) -> QueryAnalysis:
        """
        Analyze query with conversation context for enhanced classification.

        This method uses recent conversation history to:
        1. Resolve pronoun references ("it", "that property")
        2. Boost confidence when query aligns with conversation flow
        3. Detect follow-up questions and context-dependent intents

        Args:
            query: User query string
            session_history: List of recent chat messages (optional)
            max_history_messages: Maximum history messages to consider

        Returns:
            QueryAnalysis with context-enhanced classification
        """
        # First, do standard analysis
        analysis = self.analyze(query)

        # If no history, return standard analysis
        if not session_history:
            return analysis

        # Extract context signals from recent messages
        context = self._extract_context_signals(session_history[-max_history_messages:])

        # Apply context enhancements
        analysis = self._apply_context(analysis, context, query.lower())

        return analysis

    def _extract_context_signals(self, messages: List[Any]) -> Dict[str, Any]:
        """Extract context signals from recent messages."""
        signals: Dict[str, Any] = {
            "mentioned_properties": [],
            "mentioned_locations": [],
            "last_intent": None,
            "last_price_range": None,
            "has_property_context": False,
        }

        for msg in messages:
            content = ""
            if hasattr(msg, "content"):
                content = msg.content.lower()
            elif isinstance(msg, dict):
                content = msg.get("content", "").lower()

            if not content:
                continue

            # Check for property references
            if any(kw in content for kw in ["property", "apartment", "house", "listing"]):
                signals["has_property_context"] = True

            # Check for city references
            city_match = self.CITY_PATTERN.search(content)
            if city_match:
                city_str = city_match.group(0).lower()
                for canonical, variants in self.CITY_VARIANTS.items():
                    if any(v in city_str for v in variants):
                        signals["mentioned_locations"].append(canonical)
                        break

            # Check for price mentions
            prices = self.PRICE_PATTERN.findall(content)
            if prices:
                try:
                    price_vals = [float(p.replace("$", "").replace(",", "")) for p in prices]
                    if price_vals:
                        signals["last_price_range"] = (
                            min(price_vals),
                            max(price_vals),
                        )
                except ValueError:
                    pass

        return signals

    def _apply_context(
        self,
        analysis: QueryAnalysis,
        context: Dict[str, Any],
        query_lower: str,
    ) -> QueryAnalysis:
        """Apply context to enhance analysis."""

        # Check for pronoun references that need context
        pronoun_patterns = [
            r"\bit\b",
            r"\bthis\b",
            r"\bthat\b",
            r"\bthe one\b",
            r"\bthe property\b",
        ]
        has_pronoun = any(re.search(p, query_lower) for p in pronoun_patterns)

        # If query has pronouns and context has properties, boost DOCUMENT_QA
        if has_pronoun and context.get("has_property_context"):
            # Update to DOCUMENT_QA intent
            if analysis.primary_intent == QueryIntent.PROPERTY_SEARCH:
                analysis.primary_intent = QueryIntent.DOCUMENT_QA
                analysis.intent = QueryIntent.CONVERSATION
                analysis.confidence = min(analysis.confidence + 0.2, 1.0)
                if "context_resolved" not in analysis.ambiguity_signals:
                    analysis.ambiguity_signals.append("context_resolved")

        # If query mentions location and context has location, boost confidence
        if context.get("mentioned_locations"):
            city_match = self.CITY_PATTERN.search(query_lower)
            if city_match:
                analysis.confidence = min(analysis.confidence + 0.1, 1.0)

        return analysis
