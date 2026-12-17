"""
ChromaDB vector store implementation with persistence.

This module provides a persistent vector store for property embeddings
using ChromaDB with FastEmbed embeddings.

The package is split along the seams of the concern:
- `runtime`: the Chroma client, the FastEmbed class, the keyword scorer and
  the pool the background indexing runs on
- `errors`: the two failures the store reports - a catalogue that could not
  be written and a catalogue that could not be read
- `documents`: the conversion of a listing into the document the catalogue
  holds
- `embeddings`: the embedding model and the collection behind the store
- `collection`: writing and reading the catalogue of listings
- `search`: the filters, the search and the retriever
- `maintenance`: clearing, statistics and deletions
- `store`: the store itself and its factory
"""

import logging

from config.settings import settings

from . import runtime
from .collection import CollectionMixin
from .documents import DocumentMixin
from .embeddings import EmbeddingsMixin
from .errors import VectorStoreUnavailable, VectorStoreWriteError
from .maintenance import MaintenanceMixin
from .runtime import (
    BM25Okapi,
    Chroma,
    _ChromaSettings,
    _get_indexing_executor,
    _load_fastembed_embeddings,
)
from .search import SearchMixin
from .store import ChromaPropertyStore, get_vector_store

# Configure logger - the name is the one the module had before the split, so
# a filter on "vector_store.chroma_store" still catches the records.
logger = logging.getLogger("vector_store.chroma_store")

# The pieces the runtime replaces at call time: the FastEmbed class, whether
# its heavy import was already tried, and the pool the indexing runs on.
_FastEmbedEmbeddings = None
_FastEmbedImportChecked = False
_INDEXING_EXECUTOR = None

__all__ = [
    "BM25Okapi",
    "Chroma",
    "ChromaPropertyStore",
    "CollectionMixin",
    "DocumentMixin",
    "EmbeddingsMixin",
    "MaintenanceMixin",
    "SearchMixin",
    "VectorStoreUnavailable",
    "VectorStoreWriteError",
    "_ChromaSettings",
    "_FastEmbedEmbeddings",
    "_FastEmbedImportChecked",
    "_INDEXING_EXECUTOR",
    "_get_indexing_executor",
    "_load_fastembed_embeddings",
    "get_vector_store",
    "logger",
    "runtime",
    "settings",
]
