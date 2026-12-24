"""
Deciding what to do with a query before it is answered.

The domain guard, the routing decision, the metrics the classification
leaves behind and the retrieval itself live here.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, cast

from langchain_core.documents import Document

from agents.classification_metrics import (
    ClassificationMetrics,
    log_classification_metrics,
)
from agents.query_analyzer import (
    QueryAnalysis,
    QueryIntent,
    RoutingThresholds,
)
from core.security_utils import sanitize_for_log

from ._logger import logger
from .base import HybridAgentBase


class HybridRoutingMixin(HybridAgentBase):
    """
    The routing half of the agent: the guard, the route, the metrics and
    the retrieval.
    """

    def _domain_guard(self, query: str) -> Optional[Dict[str, Any]]:
        q = (query or "").strip()
        ql = q.lower()
        if not q:
            return None

        capability_markers = [
            "what can you do",
            "how can you help",
            "what are your capabilities",
            "what are the possibilities",
            "help me",
            "what can i ask",
            "что ты умеешь",
            "как ты можешь помочь",
            "какие возможности",
            "что ты можешь",
        ]
        if any(m in ql for m in capability_markers):
            internet_hint = (
                "Web research is enabled: I can search the web and cite sources."
                if self.internet_enabled
                else "Web research is currently disabled: I won't use the internet unless it is enabled."
            )
            answer = (
                "I'm a specialized Real Estate Assistant. I can help with:\n"
                "- Finding and filtering listings (city, price, rooms, amenities)\n"
                "- Comparing properties and explaining tradeoffs\n"
                "- Mortgage calculations and affordability scenarios\n"
                "- Market questions (pricing, trends) using either your data or web sources when enabled\n"
                "- Drafting messages to agents/landlords and negotiation checklists\n\n"
                f"{internet_hint}"
            )
            try:
                self.memory.save_context({"input": q}, {"answer": answer})
            except Exception as e:
                logger.warning("Failed to save capabilities response to memory: %s", e)
            return {
                "answer": answer,
                "source_documents": [],
                "method": "capabilities",
                "intent": QueryIntent.GENERAL_QUESTION.value,
            }

        out_of_domain_markers = [
            "recipe",
            "cook",
            "cooking",
            "bake",
            "cookie",
            "cake",
            "pizza",
            "пирож",
            "рецепт",
            "готов",
            "печь",
        ]
        if any(m in ql for m in out_of_domain_markers):
            answer = (
                "I can't help with that because I'm specialized in real estate.\n"
                "Ask me about finding a property, comparing options, mortgages, locations, or market conditions."
            )
            try:
                self.memory.save_context({"input": q}, {"answer": answer})
            except Exception as e:
                logger.warning("Failed to save out-of-domain response to memory: %s", e)
            return {
                "answer": answer,
                "source_documents": [],
                "method": "out_of_domain",
                "intent": QueryIntent.GENERAL_QUESTION.value,
            }

        return None

    def _determine_route(self, analysis: QueryAnalysis) -> str:
        """Determine routing based on confidence and complexity.

        Args:
            analysis: Query analysis result

        Returns:
            Route name: "rag", "agent", or "hybrid"
        """
        confidence = analysis.confidence

        # High confidence - use classified route directly
        if confidence >= RoutingThresholds.HIGH_CONFIDENCE:
            if analysis.should_use_rag_only():
                return "rag"
            elif analysis.should_use_agent():
                return "agent"
            else:
                return "hybrid"

        # Medium confidence - use hybrid approach
        if confidence >= RoutingThresholds.MEDIUM_CONFIDENCE:
            return "hybrid"

        # Low confidence - default to hybrid for safety
        # (could trigger LLM fallback or clarification in future)
        return "hybrid"

    def _log_metrics(
        self,
        analysis: QueryAnalysis,
        session_id: Optional[str],
        query: str,
        processing_time_ms: float,
        route_taken: str,
        tools_used: Optional[List[Any]] = None,
    ) -> None:
        """Log classification metrics for quality tracking.

        Args:
            analysis: Query analysis result
            session_id: Session identifier (default: the one of the memory)
            query: Original query
            processing_time_ms: Processing time in milliseconds
            route_taken: Route that was used (rag, agent, hybrid)
            tools_used: List of tools/interactions used
        """
        try:
            if session_id is None:
                # The question of an account is found by its conversation when the
                # account is deleted (services/chat_history.py).
                kept = getattr(getattr(self.memory, "chat_memory", None), "session_id", None)
                session_id = kept if isinstance(kept, str) else None

            # Extract tool names from intermediate steps if available
            tool_names: List[str] = []
            if tools_used:
                for step in tools_used:
                    if isinstance(step, tuple) and len(step) > 0:
                        action = step[0]
                        if hasattr(action, "tool"):
                            tool_names.append(action.tool)
                        elif isinstance(action, dict):
                            tool_names.append(action.get("tool", "unknown"))

            metrics = ClassificationMetrics(
                timestamp=datetime.now(),
                session_id=session_id,
                query=query[:500] if len(query) > 500 else query,
                query_length=len(query),
                primary_intent=analysis.intent,
                secondary_intents=analysis.secondary_intents,
                confidence=analysis.confidence,
                complexity=analysis.complexity,
                processing_time_ms=processing_time_ms,
                route_taken=route_taken,
                tools_used=tool_names,
                user_feedback=None,
                language_detected="en",  # Could be enhanced with language detection
                ambiguity_signals=[],  # Could be extracted from analysis
            )
            log_classification_metrics(metrics)
        except Exception as e:
            logger.warning("Failed to log classification metrics: %s", sanitize_for_log(e))

    def get_sources_for_query(self, query: str, k: int = 5) -> List[Document]:
        analysis = self.analyzer.analyze(query)
        if analysis.intent in [QueryIntent.CALCULATION, QueryIntent.GENERAL_QUESTION]:
            return []
        return self._retrieve_documents(query, analysis, k=k)

    def _retrieve_documents(
        self, query: str, analysis: QueryAnalysis, k: int = 5
    ) -> List[Document]:
        """
        Retrieve documents using hybrid search with explicit filters if available.

        Args:
            query: User query
            analysis: Query analysis result
            k: Number of documents to retrieve

        Returns:
            List of relevant documents
        """
        # Check if we have extracted filters
        filters = analysis.extracted_filters

        # Check if retriever supports explicit filtering (HybridPropertyRetriever)
        if filters and hasattr(self.retriever, "search_with_filters"):
            if self.verbose:
                logger.info("Using hybrid search with filters: %s", sanitize_for_log(filters))
            return cast(List[Document], self.retriever.search_with_filters(query, filters, k=k))

        # Fallback to standard retrieval
        if self.verbose:
            logger.info("Using standard retrieval")
        docs = self.retriever.invoke(query)  # type: ignore[attr-defined]
        return docs[:k]  # type: ignore[no-any-return]

    async def _aretrieve_documents(
        self, query: str, analysis: QueryAnalysis, k: int = 5
    ) -> List[Document]:
        filters = analysis.extracted_filters

        if filters and hasattr(self.retriever, "asearch_with_filters"):
            if self.verbose:
                logger.info("Using async hybrid search with filters: %s", filters)
            return cast(
                List[Document], await self.retriever.asearch_with_filters(query, filters, k=k)
            )

        if self.verbose:
            logger.info("Using async standard retrieval")
        docs = await self.retriever.ainvoke(query)  # type: ignore[attr-defined]
        return docs[:k]  # type: ignore[no-any-return]
