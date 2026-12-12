"""
The RAG-only agent and the factory that builds either agent.

`SimpleRAGAgent` is the lightweight alternative for when the tools are not
needed; `create_hybrid_agent` is what the application asks for.
"""

from typing import Any, Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.retrievers import BaseRetriever

from agents.intent_prompts import rag_combine_chain_kwargs
from ai.buffer_memory import ConversationBufferMemory

from ._logger import logger
from .core import HybridPropertyAgent


class SimpleRAGAgent:
    """
    Simple RAG-only agent for when tools aren't needed.

    This is a lightweight alternative to the full hybrid agent.
    """

    def __init__(
        self,
        llm: BaseChatModel,
        retriever: BaseRetriever,
        memory: Optional[ConversationBufferMemory] = None,
        verbose: bool = False,
    ) -> None:
        """Initialize simple RAG agent."""
        from . import ConversationalRetrievalChain as _ConversationalRetrievalChain

        self.llm = llm
        self.retriever = retriever
        self.memory = memory or ConversationBufferMemory(
            memory_key="chat_history", return_messages=True, output_key="answer"
        )
        self.verbose = verbose

        self.chain = _ConversationalRetrievalChain.from_llm(
            llm=llm,
            retriever=retriever,
            memory=self.memory,
            return_source_documents=True,
            verbose=verbose,
            combine_docs_chain_kwargs=rag_combine_chain_kwargs(),
        )

    def process_query(self, query: str) -> Dict[str, Any]:
        """Process query with RAG."""
        try:
            response = self.chain({"question": query})

            return {
                "answer": response["answer"],
                "source_documents": response.get("source_documents", []),
                "method": "rag_only",
            }

        except Exception as e:
            # A model that failed is not an answer: the raw provider error
            # goes to the log and to the `error` field, and the answer says
            # what a reader can act on.
            logger.error("The RAG-only query failed: %s", e, exc_info=True)
            return {
                "answer": (
                    "I could not answer that right now: the model is temporarily "
                    "unavailable. Please try again in a moment."
                ),
                "source_documents": [],
                "method": "rag_only",
                "error": str(e),
            }

    def get_sources_for_query(self, query: str, k: int = 5) -> List[Document]:
        try:
            return self.retriever.invoke(query)[:k]  # type: ignore[attr-defined,no-any-return]
        except Exception as e:
            logger.warning("SimpleRAGAgent retrieval failed: %s", e)
            return []

    def clear_memory(self) -> None:
        """Clear conversation memory."""
        self.memory.clear()


def create_hybrid_agent(
    llm: BaseChatModel,
    retriever: BaseRetriever,
    memory: Optional[ConversationBufferMemory] = None,
    use_tools: bool = True,
    internet_enabled: bool = False,
    searxng_url: Optional[str] = None,
    web_search_max_results: int = 5,
    web_fetch_timeout_seconds: float = 10.0,
    web_fetch_max_bytes: int = 300_000,
    web_allowlist_domains: Optional[List[str]] = None,
    verbose: bool = False,
) -> HybridPropertyAgent | SimpleRAGAgent:
    """
    Factory function to create an agent.

    Args:
        llm: Language model
        retriever: Vector store retriever
        memory: Optional memory instance
        use_tools: Whether to use tool-based agent (default: True)
        verbose: Enable verbose output

    Returns:
        HybridPropertyAgent or SimpleRAGAgent
    """
    if use_tools:
        return HybridPropertyAgent(
            llm=llm,
            retriever=retriever,
            memory=memory,
            internet_enabled=internet_enabled,
            searxng_url=searxng_url,
            web_search_max_results=web_search_max_results,
            web_fetch_timeout_seconds=web_fetch_timeout_seconds,
            web_fetch_max_bytes=web_fetch_max_bytes,
            web_allowlist_domains=web_allowlist_domains,
            verbose=verbose,
        )
    else:
        return SimpleRAGAgent(llm=llm, retriever=retriever, memory=memory, verbose=verbose)
