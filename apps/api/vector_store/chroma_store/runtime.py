"""The runtime the vector store runs on.

The Chroma client, the FastEmbed class and the BM25 scorer are held by the
package namespace (``vector_store.chroma_store``) so that a test - or a
deployment - can replace one of them while the store is running. The
accessors below read the package namespace at call time, so a replacement
reaches the code that uses it.
"""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

try:
    from langchain_chroma import Chroma
except Exception:
    Chroma = None  # type: ignore[misc,assignment]

_ChromaSettings: Any = None
try:
    from chromadb.config import Settings as _ChromaSettings
except Exception:
    _ChromaSettings = None

try:
    from rank_bm25 import BM25Okapi
except ImportError:
    BM25Okapi = None


def package() -> Any:
    """The package namespace, where the replaceable pieces live."""
    return sys.modules[__package__]


def chroma_class() -> Any:
    """The Chroma client in use, as the package namespace holds it."""
    return getattr(package(), "Chroma", None)


def chroma_settings_class() -> Any:
    """The Chroma settings class, as the package namespace holds it."""
    pkg = package()
    current = getattr(pkg, "_ChromaSettings", None)
    if current is not None:
        return current
    return _ChromaSettings


def bm25_class() -> Any:
    """The keyword scorer in use, as the package namespace holds it."""
    return getattr(package(), "BM25Okapi", None)


def store_settings() -> Any:
    """The settings the store runs on, as the package namespace holds them."""
    return getattr(package(), "settings", None)


def _load_fastembed_embeddings() -> Any:
    """Import the fastembed embeddings on first use, not on import.

    The import pulls in onnxruntime, and that costs a few hundred megabytes of
    resident memory before the API has served a single request. A demo
    deployment on a 512 Mi instance was killed for memory before it could
    answer its health check, so the heavy import now happens when an
    embedding is actually built.
    """
    pkg = package()

    # A test may have replaced the class on purpose - keep it.
    current = getattr(pkg, "_FastEmbedEmbeddings", None)
    if current is not None:
        return current

    if not getattr(pkg, "_FastEmbedImportChecked", False):
        pkg._FastEmbedImportChecked = True
        try:
            from langchain_community.embeddings.fastembed import (  # type: ignore[no-redef]
                FastEmbedEmbeddings as _FastEmbedEmbeddings,
            )
        except Exception:
            pass
        else:
            pkg._FastEmbedEmbeddings = _FastEmbedEmbeddings

    return getattr(pkg, "_FastEmbedEmbeddings", None)


def _get_indexing_executor() -> ThreadPoolExecutor:
    """The pool the background indexing runs on."""
    pkg = package()
    executor = getattr(pkg, "_INDEXING_EXECUTOR", None)
    if executor is None:
        max_workers = int(os.getenv("CHROMA_INDEXING_WORKERS", "1") or "1")
        executor = ThreadPoolExecutor(max_workers=max_workers)
        pkg._INDEXING_EXECUTOR = executor
    return executor
