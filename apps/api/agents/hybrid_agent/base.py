"""
The state the mixins of the agent share.

The agent was one class; it is a set of mixins now, and a mixin reads the
attributes the class itself sets. These declarations say so, so the type
checker sees the whole.

The declarations are ANNOTATIONS ONLY: a class body that carries no
assignment creates no runtime attribute, so the agent's behaviour is the
same before and after this module existed. The final class keeps its own
definitions, and they win.
"""

from typing import Any, Callable, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.retrievers import BaseRetriever

from agents.query_analyzer import QueryAnalyzer
from ai.buffer_memory import ConversationBufferMemory


class HybridAgentBase:
    """The state every mixin of the agent reads."""

    # The pieces the constructor assembles.
    llm: BaseChatModel
    retriever: BaseRetriever
    memory: ConversationBufferMemory
    analyzer: QueryAnalyzer
    verbose: bool
    internet_enabled: bool
    searxng_url: Optional[str]
    web_search_max_results: int
    web_fetch_timeout_seconds: float
    web_fetch_max_bytes: int
    web_allowlist_domains: List[str]
    tools: List[Any]
    rag_chain: Any
    tool_agent: Any
    last_source_documents: List[Any]

    # The helpers the final class owns and the mixins call.
    _memory_section: Callable[..., Any]
    _join_prompt_sections: Callable[..., Any]
    _rag_chain_for: Callable[..., Any]
    _get_tool_agent_for_intent: Callable[..., Any]
    _domain_guard: Callable[..., Any]
    process_query: Callable[..., Any]

    # The retrieval, which lives in the routing mixin and is called from
    # the processing and the streaming ones.
    _retrieve_documents: Callable[..., Any]
    _aretrieve_documents: Callable[..., Any]

    # The metrics the routing mixin leaves behind.
    _log_metrics: Callable[..., Any]
    _determine_route: Callable[..., Any]
    _process_with_rag: Callable[..., Any]
    _process_with_agent: Callable[..., Any]
    _process_with_web_search: Callable[..., Any]
    _process_hybrid: Callable[..., Any]
    _create_rag_chain: Callable[..., Any]
    _create_tool_agent: Callable[..., Any]
    _tool_agent_cache: Dict[Any, Any]
