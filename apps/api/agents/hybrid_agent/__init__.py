"""
Hybrid agent system combining RAG and tool-based agents.

This package provides intelligent orchestration between:
- Simple RAG for straightforward queries
- Tool-based agent for complex tasks
- Hybrid approach combining both

Enhanced with:
- Context-aware classification using session history
- Intent-specific prompts for better responses
- Classification metrics logging for quality tracking
- Confidence-based routing decisions

The package is split along the seams of the concern:
- `prompts`: the system prompts the tool agent is built from
- `core`: the agent's construction, its RAG chain and its tool agent
- `routing`: the domain guard, the routing decision, the metrics and the
  retrieval
- `processing`: the four answering paths - RAG, web, agent and hybrid
- `streaming`: the streaming variant of those paths
- `simple_rag`: the RAG-only agent and the factory that builds either
- `constants`: what a failed stream says
"""

import datetime
import json
import logging
import time
from typing import Any, AsyncIterator, Dict, List, Optional, cast

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool

from agents.classification_metrics import (
    ClassificationMetrics,
    init_metrics_db,
    log_classification_metrics,
)
from agents.intent_prompts import (
    buyer_record_block,
    get_system_prompt_for_intent,
    rag_combine_chain_kwargs,
    retrieved_listings_block,
)
from agents.query_analyzer import (
    Complexity,
    QueryAnalysis,
    QueryAnalyzer,
    QueryIntent,
    RoutingThresholds,
    Tool,
)
from agents.web_research_agent import WebResearchAgent, WebResearchConfig
from ai.buffer_memory import ConversationBufferMemory
from core.security_utils import sanitize_for_log
from tools.property_tools import create_property_tools
from utils.llm_content import content_to_text
from utils.tool_calls import build_tool_call

try:
    from langchain.agents import AgentExecutor, create_openai_tools_agent  # type: ignore
    from langchain.chains import ConversationalRetrievalChain
except ImportError:
    from langchain_classic.agents import (  # type: ignore[no-redef]
        AgentExecutor,
        create_openai_tools_agent,
    )
    from langchain_classic.chains import ConversationalRetrievalChain  # type: ignore[no-redef]

from .constants import STREAM_FAILURE_MESSAGE
from .core import HybridPropertyAgent
from .simple_rag import SimpleRAGAgent, create_hybrid_agent

# The log records keep the name the module had before the split, so an
# operator's filter on "agents.hybrid_agent" still catches them. It is set
# after the submodules are loaded because they read it through the package
# namespace, and a module that held its own reference would miss a patch.
logger = logging.getLogger("agents.hybrid_agent")

__all__ = [
    "AgentExecutor",
    "Any",
    "AsyncIterator",
    "Dict",
    "List",
    "Optional",
    "cast",
    "datetime",
    "json",
    "time",
    "BaseChatModel",
    "BaseRetriever",
    "BaseTool",
    "ChatPromptTemplate",
    "ClassificationMetrics",
    "Complexity",
    "ConversationalRetrievalChain",
    "ConversationBufferMemory",
    "Document",
    "HybridPropertyAgent",
    "MessagesPlaceholder",
    "PromptTemplate",
    "QueryAnalysis",
    "QueryAnalyzer",
    "QueryIntent",
    "RoutingThresholds",
    "STREAM_FAILURE_MESSAGE",
    "SimpleRAGAgent",
    "Tool",
    "WebResearchAgent",
    "WebResearchConfig",
    "buyer_record_block",
    "build_tool_call",
    "content_to_text",
    "create_hybrid_agent",
    "create_openai_tools_agent",
    "create_property_tools",
    "get_system_prompt_for_intent",
    "init_metrics_db",
    "log_classification_metrics",
    "logger",
    "rag_combine_chain_kwargs",
    "retrieved_listings_block",
    "sanitize_for_log",
]
