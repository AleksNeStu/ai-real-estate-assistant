"""
The hybrid agent itself: what it is made of and how it answers.

The agent's construction, the RAG chain it answers simple questions with,
the tool agent it answers complex ones with and the entry point that
chooses between them live here. The routing, the answering and the
streaming live in the mixins this class is built from.
"""

import time
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool

from agents.classification_metrics import init_metrics_db
from agents.intent_prompts import (
    buyer_record_block,
    get_system_prompt_for_intent,
    rag_combine_chain_kwargs,
)
from agents.query_analyzer import (
    QueryAnalyzer,
    QueryIntent,
    Tool,
)
from ai.buffer_memory import ConversationBufferMemory
from core.security_utils import sanitize_for_log

# The LangChain classes are imported through the package, so the names the
# package exposes are the ones this module works with - and a test that
# patches `agents.hybrid_agent.AgentExecutor` still reaches the constructor.
from . import AgentExecutor, ConversationalRetrievalChain
from ._logger import logger
from .processing import HybridProcessingMixin
from .prompts import GENERIC_OPENING, REACT_AGENT_TEMPLATE, SCOPE_AND_CAPABILITIES
from .routing import HybridRoutingMixin
from .streaming import HybridStreamingMixin


class HybridPropertyAgent(
    HybridRoutingMixin,
    HybridProcessingMixin,
    HybridStreamingMixin,
):
    """
    Hybrid agent that intelligently routes queries to RAG or tool-based processing.

    This agent:
    1. Analyzes incoming queries
    2. Routes simple queries to RAG
    3. Routes complex queries to tool-based agent
    4. Combines both approaches when needed
    """

    def __init__(
        self,
        llm: BaseChatModel,
        retriever: BaseRetriever,
        memory: Optional[ConversationBufferMemory] = None,
        tools: Optional[List[BaseTool]] = None,
        internet_enabled: bool = False,
        searxng_url: Optional[str] = None,
        web_search_max_results: int = 5,
        web_fetch_timeout_seconds: float = 10.0,
        web_fetch_max_bytes: int = 300_000,
        web_allowlist_domains: Optional[List[str]] = None,
        verbose: bool = False,
    ):
        """
        Initialize hybrid agent.

        Args:
            llm: Language model
            retriever: Vector store retriever
            memory: Conversation memory
            tools: List of tools (defaults to property tools)
            verbose: Enable verbose output
        """
        # The tools are resolved through the package namespace, so a test
        # that patches `agents.hybrid_agent.create_property_tools` still
        # reaches this constructor.
        from . import create_property_tools as _create_property_tools

        self.llm = llm
        self.retriever = retriever
        self.memory = memory or ConversationBufferMemory(
            memory_key="chat_history", return_messages=True, output_key="answer"
        )

        # Try to extract vector_store from retriever to enable tool actions
        vector_store = getattr(retriever, "vector_store", None)
        self.tools = tools or _create_property_tools(vector_store=vector_store, llm=llm)

        self.verbose = verbose
        self.internet_enabled = bool(internet_enabled)
        self.searxng_url = str(searxng_url).strip() if searxng_url else None
        self.web_search_max_results = int(web_search_max_results)
        self.web_fetch_timeout_seconds = float(web_fetch_timeout_seconds)
        self.web_fetch_max_bytes = int(web_fetch_max_bytes)
        self.web_allowlist_domains = list(web_allowlist_domains) if web_allowlist_domains else []

        # Initialize query analyzer
        self.analyzer = QueryAnalyzer()

        # Initialize metrics database for classification tracking
        try:
            init_metrics_db()
        except Exception as e:
            logger.warning("Failed to initialize metrics database: %s", sanitize_for_log(e))

        # Cache for intent-specific tool agents
        self._tool_agent_cache: Dict[QueryIntent, AgentExecutor] = {}

        # Initialize RAG chain
        self.rag_chain = self._create_rag_chain()

        # The documents the LAST answer was built from. The streaming paths
        # yield strings only, so without this the caller would have to run a
        # SECOND retrieval to learn what the answer was made of - and a second
        # retrieval is a different answer (a different query, a different k).
        self.last_source_documents: list[Any] = []

        # Initialize default tool agent
        self.tool_agent = self._create_tool_agent()

    def _create_rag_chain(self) -> ConversationalRetrievalChain:
        """Create RAG chain for simple queries.

        The chain carries the repo's own combine prompt: the deployment's own
        words at the system role, the retrieved listings quoted as data at the
        human role. The langchain default puts the retrieved text in a SYSTEM
        message, which turns every listing into an instruction.
        """
        from . import ConversationalRetrievalChain as _ConversationalRetrievalChain

        return _ConversationalRetrievalChain.from_llm(
            llm=self.llm,
            retriever=self.retriever,
            memory=self.memory,
            return_source_documents=True,
            verbose=self.verbose,
            combine_docs_chain_kwargs=rag_combine_chain_kwargs(),
        )

    @staticmethod
    def _join_prompt_sections(*sections: Optional[str]) -> str:
        """
        Join prompt sections with a blank line between them.

        An empty section is dropped, so a buyer with no memory gets exactly
        the prompt that was built before the memory existed.
        """
        return "\n\n".join(section for section in sections if section)

    @staticmethod
    def _memory_section(buyer_memory: Optional[str]) -> str:
        """
        The buyer's memory as a fenced record, capped so it can never crowd the listings.

        The fence is what makes the record read as DATA: the buyer's own words
        travel between two markers, so the model sees quoted material instead
        of the latest thing it was told.

        The fence is closed by the CODE (Task #157): a marker that reaches the
        record is removed from it, so the record cannot step out of its own
        fence and put the rest of the prompt outside it.

        The fence itself is built in ONE place - agents.intent_prompts -
        because the web research quotes the same record (Task #158), and a
        fence that holds in one prompt has to hold in the other.

        Args:
            buyer_memory: The already-assembled block, or nothing.

        Returns:
            The fenced record, or an empty string when there is no memory.
        """
        return buyer_record_block(buyer_memory)

    def _rag_chain_for(self, buyer_memory: Optional[str]):
        """
        The RAG chain to answer with, carrying the buyer's memory.

        The chain owns its own prompt, so the memory is added to the combine
        step - a copy of the chain whose answer prompt carries the block. The
        retrieved documents are untouched.

        Args:
            buyer_memory: The already-assembled block, or nothing.

        Returns:
            The chain to use. Without memory it is the chain itself, unchanged.
        """
        block = self._memory_section(buyer_memory)
        if not block:
            return self.rag_chain

        combine = getattr(self.rag_chain, "combine_docs_chain", None)
        llm_chain = getattr(combine, "llm_chain", None)
        prompt = getattr(llm_chain, "prompt", None)
        if combine is None or llm_chain is None or prompt is None:
            logger.warning("RAG chain does not expose its prompt - memory not carried")
            return self.rag_chain

        new_prompt = self._prompt_with_memory(prompt, block)
        new_combine = combine.copy(
            update={"llm_chain": llm_chain.copy(update={"prompt": new_prompt})}
        )
        return self.rag_chain.copy(update={"combine_docs_chain": new_combine})

    @staticmethod
    def _prompt_with_memory(prompt, memory: str):
        """
        A copy of the chain's prompt with the buyer's memory added to it.

        The record goes in as a HUMAN message, never as a system one: a
        system message is an instruction to the model, and the record is the
        buyer's own words - which a hostile listing title can plant.

        Args:
            prompt: The prompt the chain owns.
            memory: The buyer's memory block.

        Returns:
            The prompt to use. The original is never modified.
        """
        # The memory is DATA, never a template. Its braces are escaped so a
        # stored fact like "note: flat {2 bedrooms}" cannot be read as a
        # template variable - which would raise at format time and take the
        # whole answer down with it.
        safe_memory = memory.replace("{", "{{").replace("}", "}}")
        if isinstance(prompt, ChatPromptTemplate):
            return ChatPromptTemplate.from_messages([*prompt.messages, ("human", safe_memory)])
        if isinstance(prompt, PromptTemplate):
            # The record is appended AFTER the body: the instruction the prompt
            # was written to carry comes first, the quoted data last.
            return PromptTemplate(
                template=f"{prompt.template}\n\n{safe_memory}",
                input_variables=list(prompt.input_variables),
                partial_variables=dict(prompt.partial_variables),
            )
        logger.warning("Unsupported prompt type for the buyer memory - memory not carried")
        return prompt

    def _create_tool_agent(self, intent: Optional[QueryIntent] = None) -> AgentExecutor:
        """Create tool-based agent for complex queries.

        Args:
            intent: Optional intent to select intent-specific system prompt.
                   If None, uses default generic prompt.
        """
        from . import AgentExecutor as _AgentExecutor
        from . import create_openai_tools_agent as _create_openai_tools_agent

        # Get intent-specific system prompt or use default.
        #
        # The prompt is assembled here, as a literal, on purpose: the
        # repository's own SAST rule tells the agent's OWN prompt from data
        # that came from outside by the shape of the assignment, and a
        # variable that was assigned a literal in this function is the
        # prompt.
        if intent:
            base_prompt = f"{get_system_prompt_for_intent(intent)}\n\n{SCOPE_AND_CAPABILITIES}"
        else:
            base_prompt = f"{GENERIC_OPENING}\n\n{SCOPE_AND_CAPABILITIES}"

        # Create prompt template for tool agent
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", base_prompt),
                MessagesPlaceholder(variable_name="chat_history", optional=True),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )

        try:
            if _create_openai_tools_agent is None:
                raise ImportError("create_openai_tools_agent not available")
            agent = _create_openai_tools_agent(llm=self.llm, tools=self.tools, prompt=prompt)
            return _AgentExecutor(
                agent=agent,
                tools=self.tools,
                memory=self.memory,
                verbose=self.verbose,
                return_intermediate_steps=True,
            )
        except Exception as e:
            # Fallback for older LangChain versions or missing function
            logger.warning("openai_tools_agent not available, falling back to react_agent: %s", e)
            from langchain_core.prompts import PromptTemplate

            try:
                from langchain.agents import create_react_agent  # type: ignore[attr-defined]
            except ImportError:
                from langchain_classic.agents import create_react_agent  # type: ignore[no-redef]

            # nosemgrep: langchain.prompt-injection - template is static, no user input
            prompt = PromptTemplate.from_template(  # type: ignore[assignment]
                REACT_AGENT_TEMPLATE
            )

            agent = create_react_agent(llm=self.llm, tools=self.tools, prompt=prompt)
            return _AgentExecutor(
                agent=agent,
                tools=self.tools,
                memory=self.memory,
                verbose=self.verbose,
                return_intermediate_steps=True,
            )

    def _get_tool_agent_for_intent(self, intent: QueryIntent) -> AgentExecutor:
        """Get or create a tool agent with intent-specific prompts.

        Uses caching to avoid recreating agents for the same intent.

        Args:
            intent: The query intent to get agent for

        Returns:
            AgentExecutor configured with intent-specific prompt
        """
        if intent not in self._tool_agent_cache:
            self._tool_agent_cache[intent] = self._create_tool_agent(intent)
        return self._tool_agent_cache[intent]

    def process_query(
        self,
        query: str,
        return_analysis: bool = False,
        session_id: Optional[str] = None,
        session_history: Optional[List[Any]] = None,
        buyer_memory: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process a query using the hybrid approach.

        Args:
            query: User query
            return_analysis: Whether to include query analysis in response
            session_id: Optional session ID for metrics tracking
            session_history: Optional list of recent chat messages for context
            buyer_memory: Optional block of what the buyer has already told
                us, already assembled by the caller. Without it the prompt is
                exactly the one this agent built before the memory existed.

        Returns:
            Dictionary with answer, sources, and optional analysis
        """
        start_time = time.time()

        # Every turn starts from a clean slate: the documents of the PREVIOUS
        # turn are not the documents of this one.
        self.last_source_documents = []

        guard = self._domain_guard(query)
        if guard:
            if return_analysis:
                guard["analysis"] = self.analyzer.analyze(query).dict()
            return guard

        # Use context-aware classification if session history provided
        if session_history:
            analysis = self.analyzer.analyze_with_context(query, session_history=session_history)
        else:
            analysis = self.analyzer.analyze(query)

        processing_time_ms = (time.time() - start_time) * 1000

        if self.internet_enabled and (
            analysis.requires_external_data or Tool.WEB_SEARCH in analysis.tools_needed
        ):
            result = self._process_with_web_search(query, analysis, buyer_memory=buyer_memory)
            if return_analysis:
                result["analysis"] = analysis.dict()
            self._log_metrics(
                analysis=analysis,
                session_id=session_id,
                query=query,
                processing_time_ms=processing_time_ms,
                route_taken="web_search",
            )
            return result
        if (
            analysis.requires_external_data or Tool.WEB_SEARCH in analysis.tools_needed
        ) and not self.internet_enabled:
            result = {
                "answer": (
                    "This question likely requires up-to-date web data, but internet tools are disabled. "
                    "Enable INTERNET_ENABLED and start the search service profile to use web search."
                ),
                "source_documents": [],
                "method": "web_search_disabled",
                "intent": analysis.intent.value,
            }
            if return_analysis:
                result["analysis"] = analysis.dict()
            self._log_metrics(
                analysis=analysis,
                session_id=session_id,
                query=query,
                processing_time_ms=processing_time_ms,
                route_taken="web_search_disabled",
            )
            return result

        if self.verbose:
            logger.info("Query Analysis: %s", analysis.reasoning)
            logger.info("Confidence: %.2f", analysis.confidence)
            logger.info("Should use agent: %s", analysis.should_use_agent())

        # Route based on confidence thresholds and complexity
        route_taken = self._determine_route(analysis)

        if route_taken == "rag":
            result = self._process_with_rag(query, analysis, buyer_memory=buyer_memory)
        elif route_taken == "agent":
            result = self._process_with_agent(query, analysis, buyer_memory=buyer_memory)
        else:
            # Medium complexity or confidence - try RAG first, agent if needed
            result = self._process_hybrid(query, analysis, buyer_memory=buyer_memory)

        # Add analysis to result if requested
        if return_analysis:
            result["analysis"] = analysis.dict()

        # Log classification metrics
        self._log_metrics(
            analysis=analysis,
            session_id=session_id,
            query=query,
            processing_time_ms=processing_time_ms,
            route_taken=route_taken,
            tools_used=result.get("intermediate_steps", []),
        )

        return result

    def clear_memory(self) -> None:
        """Clear conversation memory."""
        self.memory.clear()

    def get_memory_summary(self) -> str:
        """Get summary of conversation memory."""
        return str(self.memory.load_memory_variables({}))
