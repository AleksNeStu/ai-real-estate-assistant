"""
Streaming the answer instead of returning it whole.

The three streaming paths - RAG, the tool agent and the hybrid - yield the
same JSON chunks the non-streaming paths return, and the retrieval that
fed the answer travels with them.
"""

import json
from typing import Any, AsyncIterator, Optional

from agents.intent_prompts import retrieved_listings_block
from agents.query_analyzer import Complexity, QueryAnalysis, QueryIntent
from core.security_utils import sanitize_for_log
from utils.llm_content import content_to_text
from utils.tool_calls import build_tool_call

from ._logger import logger
from .base import HybridAgentBase
from .constants import STREAM_FAILURE_MESSAGE


class HybridStreamingMixin(HybridAgentBase):
    """
    The streaming half of the agent: the same three routes, in chunks.
    """

    async def astream_query(
        self,
        query: str,
        buyer_memory: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Process a query using the hybrid approach and stream the response.

        Args:
            query: The user's question.
            buyer_memory: Optional block of what the buyer has already told
                us, already assembled by the caller.

        Yields:
            JSON string chunks containing 'content' or 'error'.
        """
        memory_block = self._memory_section(buyer_memory)
        # Every turn starts from a clean slate: the documents of the PREVIOUS
        # turn are not the documents of this one.
        self.last_source_documents = []
        try:
            guard = self._domain_guard(query)
            if guard:
                content = str(guard.get("answer") or "")
                if content:
                    yield json.dumps({"content": content})
                    return
            analysis = self.analyzer.analyze(query)
            # Without memory the helpers are called exactly as they were before
            # it existed.
            if analysis.should_use_rag_only():
                if memory_block:
                    stream = self._astream_with_rag(query, analysis, buyer_memory=memory_block)
                else:
                    stream = self._astream_with_rag(query, analysis)
                async for chunk in stream:
                    yield chunk
            elif analysis.should_use_agent():
                if memory_block:
                    stream = self._astream_with_agent(query, analysis, buyer_memory=memory_block)
                else:
                    stream = self._astream_with_agent(query, analysis)
                async for chunk in stream:
                    yield chunk
            else:
                if memory_block:
                    stream = self._astream_hybrid(query, analysis, buyer_memory=memory_block)
                else:
                    stream = self._astream_hybrid(query, analysis)
                async for chunk in stream:
                    yield chunk
        except Exception as e:
            logger.error("Streaming failed: %s", sanitize_for_log(e))
            try:
                result = self.process_query(query, buyer_memory=memory_block)
                answer = content_to_text(result.get("answer", ""))
                # A result that carries an error holds an apology, not an
                # answer: it goes out as the failure below.
                if answer and not result.get("error"):
                    yield json.dumps({"content": answer})
                    return
            except Exception as fallback_error:
                logger.error("Streaming fallback failed: %s", sanitize_for_log(fallback_error))
            # The chunk travels to the browser, so it carries a sentence a
            # reader can act on. The provider's own error text - the quota,
            # the account, the request id - stays in the log above.
            yield json.dumps({"error": STREAM_FAILURE_MESSAGE})

    async def _astream_with_rag(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream RAG response."""
        chain = self._rag_chain_for(self._memory_section(buyer_memory))
        async for event in chain.astream_events({"question": query}, version="v1"):
            kind = event["event"]
            if kind == "on_chain_end":
                # The chain's own output carries the documents the answer was
                # built from. The nested chains end first, so the last write
                # is the outer chain - and only an output that HAS documents
                # overwrites what is already known.
                output = event["data"].get("output")
                if isinstance(output, dict) and output.get("source_documents"):
                    self.last_source_documents = list(output["source_documents"])
                continue
            if kind == "on_chat_model_stream":
                content = content_to_text(event["data"]["chunk"].content)
                if content:
                    yield json.dumps({"content": content})
        retrieval = self._retrieval_call(query, self.last_source_documents)
        if retrieval:
            yield retrieval

    @staticmethod
    def _retrieval_call(query: str, documents: list[Any]) -> Optional[str]:
        """The catalogue search a retrieval branch made, as a tool call.

        The answer is built from what the search returned; the visitor sees
        that a search ran, what it was asked and how many listings it found,
        the same way a tool the agent chose is shown.
        """
        count = len(documents or [])
        call = build_tool_call(
            "property_search",
            {"query": query},
            f"{count} listing{'s' if count != 1 else ''} found",
        )
        return json.dumps({"tool_call": call}) if call else None

    async def _astream_with_agent(
        self,
        query: str,
        analysis: QueryAnalysis,
        rag_context: str = "",
        buyer_memory: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream Agent response."""

        memory_block = self._memory_section(buyer_memory)

        # Prepare input
        input_text = self._join_prompt_sections(memory_block, query)
        if rag_context:
            input_text = self._join_prompt_sections(
                memory_block,
                f"Based on this information about properties:\n\n{retrieved_listings_block(rag_context)}",
                f"Now answer this: {query}",
            )
        elif analysis.intent not in [QueryIntent.CALCULATION, QueryIntent.GENERAL_QUESTION]:
            try:
                context_docs = await self._aretrieve_documents(query, analysis, k=3)
                retrieval = self._retrieval_call(query, context_docs or [])
                if retrieval:
                    yield retrieval
                if context_docs:
                    # The properties the answer is built from. The caller needs
                    # to know them: a fact about a listing the buyer read in the
                    # prose must not be dropped because the listing is not in
                    # the citations.
                    self.last_source_documents = list(context_docs)
                    context_text = "\n\n".join(
                        [
                            f"Property {i + 1}: {doc.page_content[:200]}..."
                            for i, doc in enumerate(context_docs)
                        ]
                    )
                    input_text = self._join_prompt_sections(
                        memory_block,
                        query,
                        f"Relevant properties:\n{retrieved_listings_block(context_text)}",
                    )
            except Exception as e:
                logger.warning("Retrieval failed in stream: %s", sanitize_for_log(e))

        async for event in self.tool_agent.astream_events({"input": input_text}, version="v1"):
            kind = event["event"]
            if kind == "on_tool_end":
                # The call itself travels as data - the tool's name, the
                # arguments it was called with and what it answered. The
                # router collects these into the stream's meta event, so the
                # client draws the card from the fields instead of parsing
                # the agent's stringified step.
                call = build_tool_call(
                    event.get("name"),
                    (event.get("data") or {}).get("input"),
                    (event.get("data") or {}).get("output"),
                )
                if call:
                    yield json.dumps({"tool_call": call})
                continue
            if kind == "on_chat_model_stream":
                content = content_to_text(event["data"]["chunk"].content)
                if content:
                    yield json.dumps({"content": content})

    async def _astream_hybrid(
        self,
        query: str,
        analysis: QueryAnalysis,
        buyer_memory: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream Hybrid response."""
        memory_block = self._memory_section(buyer_memory)
        rag_response = await self._rag_chain_for(memory_block).ainvoke({"question": query})
        answer = rag_response["answer"]
        if rag_response.get("source_documents"):
            self.last_source_documents = list(rag_response["source_documents"])
        retrieval = self._retrieval_call(query, self.last_source_documents)
        if retrieval:
            yield retrieval

        if analysis.requires_computation or analysis.complexity == Complexity.COMPLEX:
            if memory_block:
                chunks = self._astream_with_agent(
                    query, analysis, rag_context=answer, buyer_memory=memory_block
                )
            else:
                chunks = self._astream_with_agent(query, analysis, rag_context=answer)
            async for chunk in chunks:
                yield chunk
        else:
            yield json.dumps({"content": answer})
