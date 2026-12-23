"""The runtime limits: LLM timeouts, the internet tools, the chat payload, the vector store, the RAG and the request size."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from ._helpers import _parse_csv_list


class RuntimeLimitFields(BaseModel):
    # LLM Request Timeouts
    llm_request_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "120")),
        description="Timeout in seconds for LLM API requests (default: 120s)",
    )
    llm_connect_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LLM_CONNECT_TIMEOUT_SECONDS", "30")),
        description="Timeout in seconds for connecting to LLM APIs (default: 30s)",
    )
    ollama_default_model: str = Field(
        default_factory=lambda: os.getenv("OLLAMA_DEFAULT_MODEL", "llama3.2:3b")
    )

    # Internet tools (optional, for demo/research)
    internet_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("INTERNET_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        )
    )
    searxng_url: Optional[str] = Field(default_factory=lambda: os.getenv("SEARXNG_URL"))
    web_search_max_results: int = Field(
        default_factory=lambda: int(os.getenv("WEB_SEARCH_MAX_RESULTS", "5"))
    )
    web_fetch_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("WEB_FETCH_TIMEOUT_SECONDS", "10"))
    )
    web_fetch_max_bytes: int = Field(
        default_factory=lambda: int(os.getenv("WEB_FETCH_MAX_BYTES", str(300_000)))
    )
    web_allowlist_domains: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("WEB_ALLOWLIST_DOMAINS"))
    )

    # Chat (SSE sources payload safety)
    chat_sources_max_items: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_SOURCES_MAX_ITEMS", "5"))
    )
    chat_source_content_max_chars: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_SOURCE_CONTENT_MAX_CHARS", "2000"))
    )
    chat_sources_max_total_bytes: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_SOURCES_MAX_TOTAL_BYTES", "20000"))
    )

    # Vector Store
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # RAG (Local Knowledge)
    rag_max_files: int = Field(default_factory=lambda: int(os.getenv("RAG_MAX_FILES", "10")))
    rag_max_file_bytes: int = Field(
        default_factory=lambda: int(os.getenv("RAG_MAX_FILE_BYTES", str(10 * 1024 * 1024)))
    )
    rag_max_total_bytes: int = Field(
        default_factory=lambda: int(os.getenv("RAG_MAX_TOTAL_BYTES", str(25 * 1024 * 1024)))
    )

    # The photos of one agent's listings, together
    workspace_photos_max_mb: int = Field(
        default_factory=lambda: int(os.getenv("WORKSPACE_PHOTOS_MAX_MB", "500"))
    )
    # The photos of everybody. Where anybody can sign up, only this protects the disk.
    workspace_photos_total_max_mb: int = Field(
        default_factory=lambda: int(os.getenv("WORKSPACE_PHOTOS_TOTAL_MAX_MB", "5000"))
    )

    # Request Size Limits
    request_max_body_size_mb: int = Field(
        default_factory=lambda: int(os.getenv("REQUEST_MAX_BODY_SIZE_MB", "10"))
    )
    request_max_upload_size_mb: int = Field(
        default_factory=lambda: int(os.getenv("REQUEST_MAX_UPLOAD_SIZE_MB", "25"))
    )
