"""
The vocabulary of the query classifier.

The intent taxonomy, the alias table that keeps the pre-Task-66 intents
working and the result model the analyzer fills in live here, so the words
the classifier speaks are in one place.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# =============================================================================
# INTENT TAXONOMY (Enhanced)
# =============================================================================


class QueryIntent(str, Enum):
    """
    Types of query intents.

    New taxonomy (Task #66):
    - PROPERTY_SEARCH: Finding/showing properties (merged simple_retrieval + filtered_search)
    - MARKET_ANALYSIS: Price trends, statistics, averages
    - COMPARISON: Comparing properties or areas
    - MORTGAGE: Mortgage/loan calculations
    - LOCATION: Neighborhood/area questions
    - DOCUMENT_QA: Questions about specific properties (context-based)
    - GENERAL: General real estate questions or out-of-domain
    """

    PROPERTY_SEARCH = "property_search"  # "Show me apartments in Krakow"
    MARKET_ANALYSIS = "market_analysis"  # "What's the average price per sqm?"
    COMPARISON = "comparison"  # "Compare properties in Warsaw vs Krakow"
    MORTGAGE = "mortgage"  # "Calculate mortgage for $200k property"
    LOCATION = "location"  # "Tell me about the Warsaw district"
    DOCUMENT_QA = "document_qa"  # "Tell me more about that property"
    GENERAL = "general"  # "How does the rental market work?"

    # Legacy aliases for backward compatibility
    # These map to new intents via INTENT_ALIASES dict below
    SIMPLE_RETRIEVAL = "simple_retrieval"  # Alias for PROPERTY_SEARCH
    FILTERED_SEARCH = "filtered_search"  # Alias for PROPERTY_SEARCH
    ANALYSIS = "analysis"  # Alias for MARKET_ANALYSIS
    CALCULATION = "calculation"  # Alias for MORTGAGE
    RECOMMENDATION = "recommendation"  # Alias with modifier
    CONVERSATION = "conversation"  # Alias for DOCUMENT_QA
    GENERAL_QUESTION = "general_question"  # Alias for GENERAL


# Backward compatibility mapping
INTENT_ALIASES: Dict[QueryIntent, QueryIntent] = {
    QueryIntent.SIMPLE_RETRIEVAL: QueryIntent.PROPERTY_SEARCH,
    QueryIntent.FILTERED_SEARCH: QueryIntent.PROPERTY_SEARCH,
    QueryIntent.ANALYSIS: QueryIntent.MARKET_ANALYSIS,
    QueryIntent.CALCULATION: QueryIntent.MORTGAGE,
    QueryIntent.RECOMMENDATION: QueryIntent.PROPERTY_SEARCH,  # With is_recommendation modifier
    QueryIntent.CONVERSATION: QueryIntent.DOCUMENT_QA,
    QueryIntent.GENERAL_QUESTION: QueryIntent.GENERAL,
}


@dataclass
class IntentModifiers:
    """
    Modifier flags that add nuance to intent classification.

    These are orthogonal to the primary intent and affect processing.
    """

    is_recommendation: bool = False  # Query asks for "best", "top", "ideal"
    is_follow_up: bool = False  # Query references previous context
    is_urgent: bool = False  # Query has urgency signals
    requires_visualization: bool = False  # Query may benefit from charts

    def to_dict(self) -> Dict[str, bool]:
        """Convert to dictionary for serialization."""
        return {
            "is_recommendation": self.is_recommendation,
            "is_follow_up": self.is_follow_up,
            "is_urgent": self.is_urgent,
            "requires_visualization": self.requires_visualization,
        }


class Complexity(str, Enum):
    """Query complexity levels."""

    SIMPLE = "simple"  # Direct retrieval, can use RAG only
    MEDIUM = "medium"  # Some filtering or simple computation
    COMPLEX = "complex"  # Requires multiple steps, tools, or reasoning


class Tool(str, Enum):
    """Available tools for query processing."""

    RAG_RETRIEVAL = "rag_retrieval"
    PYTHON_CODE = "python_code"
    CALCULATOR = "calculator"
    COMPARATOR = "comparator"
    WEB_SEARCH = "web_search"
    MORTGAGE_CALC = "mortgage_calculator"


class ProcessingStrategy(str, Enum):
    """Strategy for processing multi-intent queries."""

    SINGLE_ROUTE = "single_route"  # One dominant intent, direct routing
    SEQUENTIAL = "sequential"  # Process intents in order of weight
    HYBRID = "hybrid"  # Combine RAG + tools
    CLARIFICATION = "clarification"  # Low confidence, needs disambiguation


# Confidence thresholds for routing decisions
class RoutingThresholds:
    """Thresholds for routing decisions based on confidence."""

    HIGH_CONFIDENCE = 0.8  # Use classified route directly
    MEDIUM_CONFIDENCE = 0.5  # Use hybrid approach
    LOW_CONFIDENCE = 0.3  # Use LLM fallback or clarification


class QueryAnalysis(BaseModel):
    """
    Enhanced analysis result for a query.

    Includes multi-intent detection, confidence scoring, and intent modifiers.
    """

    query: str
    intent: QueryIntent  # Primary intent (backward compatible)
    complexity: Complexity
    requires_computation: bool = False
    requires_comparison: bool = False
    requires_external_data: bool = False
    tools_needed: List[Tool] = Field(default_factory=list)
    extracted_filters: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    reasoning: Optional[str] = None

    # New fields for enhanced classification
    primary_intent: Optional[QueryIntent] = None  # Explicit primary (same as intent for compat)
    secondary_intents: List[QueryIntent] = Field(default_factory=list)
    intent_weights: Dict[str, float] = Field(default_factory=dict)  # intent_value -> weight
    modifiers: Dict[str, bool] = Field(default_factory=dict)  # IntentModifiers serialized
    processing_strategy: ProcessingStrategy = ProcessingStrategy.SINGLE_ROUTE
    language_detected: str = "en"  # Detected language: en, ru, tr
    ambiguity_signals: List[str] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        """Set primary_intent to match intent for backward compatibility."""
        if self.primary_intent is None:
            # Use canonical intent (resolve aliases)
            self.primary_intent = INTENT_ALIASES.get(self.intent, self.intent)

    def should_use_agent(self) -> bool:
        """Determine if query needs agent-based processing."""
        return (
            self.complexity == Complexity.COMPLEX
            or self.requires_computation
            or self.requires_comparison
            or len(self.tools_needed) > 1
            or self.processing_strategy == ProcessingStrategy.SEQUENTIAL
        )

    def should_use_rag_only(self) -> bool:
        """Determine if query can be handled by RAG alone."""
        return (
            self.complexity == Complexity.SIMPLE
            and not self.requires_computation
            and not self.requires_comparison
            and Tool.RAG_RETRIEVAL in self.tools_needed
            and len(self.tools_needed) == 1
            and self.confidence >= RoutingThresholds.HIGH_CONFIDENCE
        )

    def needs_clarification(self) -> bool:
        """Check if query needs clarification due to low confidence."""
        return self.confidence < RoutingThresholds.LOW_CONFIDENCE

    def get_canonical_intent(self) -> QueryIntent:
        """Get the canonical intent (resolves aliases)."""
        return INTENT_ALIASES.get(self.intent, self.intent)
