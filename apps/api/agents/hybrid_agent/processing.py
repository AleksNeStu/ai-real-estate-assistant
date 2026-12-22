"""
The four ways the agent answers.

RAG alone, the web, the tool agent and the hybrid of RAG and the agent.
Each one returns the same shape: the answer, the documents it was built
from and the method that produced it.
"""

from typing import Any, Dict, Optional

from agents.intent_prompts import retrieved_listings_block
from agents.query_analyzer import Complexity, QueryAnalysis, QueryIntent
from agents.web_research_agent import WebResearchConfig
from utils.llm_content import content_to_text

from ._logger import logger
from .base import HybridAgentBase


class HybridProcessingMixin(HybridAgentBase):
    """
    The answering half of the agent: the four paths a query can take.
    """

    def _process_with_rag(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process simple query with RAG only."""
        if self.verbose:
            logger.info("Processing with RAG only")

        memory_block = self._memory_section(buyer_memory)

        try:
            # If we have filters, we should use them for better retrieval
            if analysis.extracted_filters:
                docs = self._retrieve_documents(query, analysis)

                # Construct context from docs
                context_text = "\n\n".join([doc.page_content for doc in docs])

                # Simple generation without history rephrasing for now
                # (Or we could implement rephrasing if needed)
                prompt = self._join_prompt_sections(
                    "Answer the question based only on the following context:",
                    retrieved_listings_block(context_text),
                    memory_block,
                    f"Question: {query}",
                )

                response_msg = self.llm.invoke(prompt)
                answer = content_to_text(
                    response_msg.content if hasattr(response_msg, "content") else response_msg
                )

                return {
                    "answer": answer,
                    "source_documents": docs,
                    "method": "rag_filtered",
                    "intent": analysis.intent.value,
                }

            # Standard RAG chain
            response = self._rag_chain_for(memory_block)({"question": query})
            source_documents = response.get("source_documents", [])
            if not source_documents and analysis.intent in {
                QueryIntent.SIMPLE_RETRIEVAL,
                QueryIntent.FILTERED_SEARCH,
                QueryIntent.RECOMMENDATION,
            }:
                return {
                    "answer": (
                        "I don't have any local listings/data to answer this yet. "
                        "Enable internet tools or ingest property data first."
                    ),
                    "source_documents": [],
                    "method": "rag",
                    "intent": analysis.intent.value,
                }

            return {
                "answer": response["answer"],
                "source_documents": source_documents,
                "method": "rag",
                "intent": analysis.intent.value,
            }

        except Exception as e:
            # A model that failed is not an answer. The raw provider error
            # stays in the log and in the `error` field - the router turns that
            # into a 503 - and the answer says what a reader can act on.
            logger.error("The RAG query failed: %s", e, exc_info=True)
            return {
                "answer": (
                    "I could not answer that right now: the model is temporarily "
                    "unavailable. Please try again in a moment."
                ),
                "source_documents": [],
                "method": "rag",
                "error": str(e),
            }

    def _process_with_web_search(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Answer through the web, with the buyer's record in the answer.

        The record is the buyer's own words - the budget, the ruled-out
        areas, the liked listings. The web branch used to drop it, so a buyer
        who had told the assistant what they wanted was answered as if they
        had told it nothing. The record reaches the research as
        DATA: it is fenced by the same builder the other branches use, and a
        page that carries the record's markers cannot forge them - the page
        text is stripped of every marker before it is quoted.

        Args:
            query: The buyer's question.
            analysis: The analysis of that question.
            buyer_memory: The already-assembled block of what the buyer has
                told us, or nothing.

        Returns:
            The answer, its sources and the steps the research took.
        """
        failure: Optional[str] = None
        try:
            # The research agent is resolved through the package namespace, so
            # a test that patches `agents.hybrid_agent.WebResearchAgent`
            # still reaches this branch.
            from . import WebResearchAgent as _WebResearchAgent

            cfg = WebResearchConfig(
                searxng_url=self.searxng_url,
                web_search_max_results=self.web_search_max_results,
                web_fetch_timeout_seconds=self.web_fetch_timeout_seconds,
                web_fetch_max_bytes=self.web_fetch_max_bytes,
                web_allowlist_domains=self.web_allowlist_domains,
            )
            agent = _WebResearchAgent(llm=self.llm, config=cfg)
            result = agent.research(query, buyer_memory=buyer_memory)
            content = str(result.get("answer") or "")
            sources = list(result.get("sources") or [])
            intermediate_steps = list(result.get("intermediate_steps") or [])
        except Exception as e:
            # A web research that failed is not an answer either: the raw
            # provider error goes to the log and to the `error` field, and the
            # router answers 503 instead of passing an error text as a reply.
            logger.error("The web research query failed: %s", e, exc_info=True)
            content = (
                "I could not answer that right now: the model is temporarily "
                "unavailable. Please try again in a moment."
            )
            sources = []
            intermediate_steps = []
            failure = str(e)

        if failure is None:
            try:
                self.memory.save_context({"input": query}, {"answer": content})
            except Exception as e:
                logger.warning("Failed to save web search response to memory: %s", e)

        return {
            "answer": content,
            "source_documents": [],
            "sources": sources,
            "method": "web_search",
            "intent": analysis.intent.value,
            "intermediate_steps": intermediate_steps,
            **({"error": failure} if failure else {}),
        }

    def _process_with_agent(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process complex query with tool agent.

        Uses intent-specific agent prompts for better responses.
        """
        if self.verbose:
            logger.info("Processing with tool agent (intent: %s)", analysis.intent.value)

        memory_block = self._memory_section(buyer_memory)

        try:
            # First, get relevant context from RAG if needed
            context_docs = []
            if analysis.intent not in [
                QueryIntent.CALCULATION,
                QueryIntent.GENERAL_QUESTION,
            ]:
                # Use hybrid retrieval with filters
                context_docs = self._retrieve_documents(query, analysis, k=3)

            # Add context to query if available
            enhanced_query = query
            if context_docs:
                context_text = "\n\n".join(
                    [
                        f"Property {i + 1}: {doc.page_content[:200]}..."
                        for i, doc in enumerate(context_docs)
                    ]
                )
                enhanced_query = self._join_prompt_sections(
                    memory_block,
                    query,
                    f"Relevant properties:\n{retrieved_listings_block(context_text)}",
                )
            elif memory_block:
                enhanced_query = self._join_prompt_sections(memory_block, query)

            # Get intent-specific agent
            agent = self._get_tool_agent_for_intent(analysis.intent)

            # Run agent
            response = agent.invoke({"input": enhanced_query})

            return {
                "answer": response["output"],
                "source_documents": context_docs,
                "method": "agent",
                "intent": analysis.intent.value,
                "intermediate_steps": response.get("intermediate_steps", []),
            }

        except Exception as e:
            # A model that failed is not an answer: the raw provider error
            # goes to the log and to the `error` field, and the answer says
            # what a reader can act on.
            logger.error("The agent query failed: %s", e, exc_info=True)
            return {
                "answer": (
                    "I could not answer that right now: the model is temporarily "
                    "unavailable. Please try again in a moment."
                ),
                "source_documents": [],
                "method": "agent",
                "error": str(e),
            }

    def _process_hybrid(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process with hybrid approach - RAG + agent capabilities."""
        if self.verbose:
            logger.info("Processing with hybrid approach")

        memory_block = self._memory_section(buyer_memory)

        try:
            # Start with RAG for property retrieval (using filtered search if applicable)
            if memory_block:
                rag_response = self._process_with_rag(query, analysis, buyer_memory=memory_block)
            else:
                rag_response = self._process_with_rag(query, analysis)

            # The model failed: its apology is not an answer to build on, and
            # the caller has to see the failure.
            if rag_response.get("error"):
                return rag_response

            # Check if RAG answer is sufficient
            answer = rag_response["answer"]
            source_docs = rag_response.get("source_documents", [])

            # If query needs computation or deeper analysis, enhance with agent
            if analysis.requires_computation or analysis.complexity == Complexity.COMPLEX:
                # Use agent to enhance the answer
                enhanced_query = self._join_prompt_sections(
                    memory_block,
                    f"Based on this information about properties:\n\n{answer}",
                    f"Now answer this: {query}",
                )

                agent_response = self.tool_agent.invoke({"input": enhanced_query})

                answer = agent_response["output"]

            return {
                "answer": answer,
                "source_documents": source_docs,
                "method": "hybrid",
                "intent": analysis.intent.value,
            }

        except Exception as e:
            # Fallback to RAG-only
            logger.warning("Hybrid processing failed, falling back to RAG-only: %s", e)
            if memory_block:
                return self._process_with_rag(query, analysis, buyer_memory=memory_block)
            return self._process_with_rag(query, analysis)
