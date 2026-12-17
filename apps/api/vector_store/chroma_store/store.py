"""The store itself: a persistent vector store for property data."""

import logging
import os
import threading
from concurrent.futures import Future
from pathlib import Path
from typing import Dict, List, Optional, Set

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import runtime
from .collection import CollectionMixin
from .documents import DocumentMixin
from .embeddings import EmbeddingsMixin
from .maintenance import MaintenanceMixin
from .runtime import Chroma
from .search import SearchMixin

logger = logging.getLogger(__name__)


class ChromaPropertyStore(
    CollectionMixin,
    DocumentMixin,
    EmbeddingsMixin,
    MaintenanceMixin,
    SearchMixin,
):
    """
    Persistent vector store for property data using ChromaDB.

    This class handles:
    - Property embedding and storage
    - Semantic search
    - Metadata filtering
    - Persistence to disk
    """

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: str = "properties",
        embedding_model: str = "BAAI/bge-small-en-v1.5",
    ):
        """
        Initialize ChromaDB vector store.

        Args:
            persist_directory: Directory for persistent storage (default: ./chroma_db)
            collection_name: Name of the collection
            embedding_model: FastEmbed model to use
        """
        # Set default persist directory
        if persist_directory is None:
            persist_directory = os.path.join(os.getcwd(), "chroma_db")

        self.persist_directory = Path(persist_directory)
        self.collection_name = collection_name

        # Create persist directory if it doesn't exist
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        # Initialize embeddings
        self.embeddings: Optional[Embeddings] = self._create_embeddings(embedding_model)

        # Initialize or load vector store
        self.vector_store: Optional[Chroma] = self._initialize_vector_store()
        self._vector_store_local = threading.local()
        self._vector_store_local.store = self.vector_store

        # Text splitter for long descriptions
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )

        self._documents: List[Document] = []
        # We no longer load all IDs into memory to avoid startup freeze
        self._doc_ids: Set[str] = set()
        # Where a listing sits in the cache above, so a listing that was
        # refreshed can be put in its place instead of beside it.
        self._doc_positions: Dict[str, int] = {}
        self._cache_lock = threading.Lock()
        self._vector_lock = threading.Lock()
        self._indexing_event = threading.Event()
        self._index_future: Optional[Future[int]] = None


def get_vector_store(
    persist_directory: Optional[str] = None,
    collection_name: str = "properties",
    embedding_model: Optional[str] = None,
) -> ChromaPropertyStore:
    """
    Get cached vector store instance.

    Args:
        persist_directory: Directory for persistent storage
        collection_name: Collection name
        embedding_model: Embedding model identifier

    Returns:
        ChromaPropertyStore instance
    """
    settings = runtime.store_settings()
    return ChromaPropertyStore(
        persist_directory=persist_directory,
        collection_name=collection_name,
        embedding_model=embedding_model or settings.embedding_model,
    )
