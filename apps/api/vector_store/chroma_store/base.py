"""The attributes the mixins of the store share.

The store was one class; it is a set of mixins now, and a mixin reads the
attributes the class itself sets. These declarations say so, so the type
checker sees the whole.

Annotations only: a class body with nothing but annotations creates no
runtime attribute, so the store behaves exactly as it did.
"""

import threading
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from .runtime import Chroma


class ChromaStoreBase:
    """The state every mixin of the store reads."""

    # The catalogue itself.
    persist_directory: Path
    collection_name: str
    embeddings: Optional[Embeddings]
    vector_store: Optional[Chroma]
    text_splitter: Any

    # The cache the store falls back to when the collection is not there.
    _documents: List[Document]
    _doc_ids: Set[str]
    _doc_positions: Dict[str, int]

    # The locks and the event that guard the cache and the collection.
    _cache_lock: threading.Lock
    _vector_lock: threading.Lock
    _indexing_event: threading.Event
    _index_future: Optional[Future[int]]

    # The per-thread handle on the collection.
    _vector_store_local: threading.local

    # The methods the mixins call on each other. They are declared, not
    # defined, so the class that owns each one still owns it.
    _get_vector_store: Callable[..., Any]
    _initialize_vector_store: Callable[..., Any]
    _create_embeddings: Callable[..., Any]
    property_to_document: Callable[..., Any]
    get_stats: Callable[..., Dict[str, Any]]
    clear: Callable[[], None]
