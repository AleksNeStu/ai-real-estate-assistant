"""
Query analyzer for classifying user intent and complexity.

This package analyzes user queries to determine:
- Query intent (property_search, market_analysis, comparison, mortgage, etc.)
- Complexity level (simple, medium, complex)
- Required tools
- Optimal routing strategy
- Confidence score for classification quality
- Multi-intent detection for complex queries

Enhanced with:
- Expanded intent taxonomy (7 intents)
- Confidence scoring based on keyword overlap and ambiguity
- Multi-intent detection for complex queries
- Intent modifiers for nuanced classification

The package is split along the seams of the concern:
- `taxonomy`: the intents, the complexity levels, the tools, the thresholds
  and the result model
- `keywords`: the multilingual keyword vocabulary, the extraction patterns
  and the word-boundary matcher
- `scoring`: the language check, the intent scores, the ambiguity signals
  and the confidence
- `routing`: the legacy intent mapping, the complexity, the tool selection
  and the processing strategy
- `filters`: the structured filters read out of a free-text query
- `context`: what the conversation before the query adds
- `analyzer`: the analyzer that puts the parts together
"""

from .analyzer import QueryAnalyzer, analyze_query, get_query_analyzer
from .context import QueryContextMixin
from .filters import QueryFilterMixin
from .keywords import (
    QueryKeywordMixin,
    _word_match,
)
from .routing import QueryRoutingMixin
from .scoring import QueryScoringMixin
from .taxonomy import (
    INTENT_ALIASES,
    Complexity,
    IntentModifiers,
    ProcessingStrategy,
    QueryAnalysis,
    QueryIntent,
    RoutingThresholds,
    Tool,
)

__all__ = [
    "Complexity",
    "INTENT_ALIASES",
    "IntentModifiers",
    "ProcessingStrategy",
    "QueryAnalysis",
    "QueryAnalyzer",
    "QueryContextMixin",
    "QueryFilterMixin",
    "QueryIntent",
    "QueryKeywordMixin",
    "QueryRoutingMixin",
    "QueryScoringMixin",
    "RoutingThresholds",
    "Tool",
    "_word_match",
    "analyze_query",
    "get_query_analyzer",
]
