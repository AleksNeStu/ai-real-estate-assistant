"""Clearing, statistics and deletions for the vector store."""

import logging
import shutil
import uuid
from typing import Any, Dict

from core.security_utils import sanitize_for_log

from .base import ChromaStoreBase

logger = logging.getLogger(__name__)


class MaintenanceMixin(ChromaStoreBase):
    """The upkeep of the catalogue the store holds."""

    def _remove_stale_index_directories(self) -> None:
        """Remove the collection index directories the persist directory holds.

        ChromaDB's ``delete_collection`` drops the collection's rows from its
        SQLite file but leaves the collection's HNSW index directory on disk.
        A later query can then meet a segment that is gone - "Error creating
        hnsw segment reader: Nothing found on disk" - and the search answers
        with an empty list instead of the documents that were just added.

        The demo makes this visible: it clears the catalogue and regenerates it
        on every start, so every restart left another index directory behind,
        and the search of the live demo answered "no results" while the
        catalogue held 250 listings.

        Only directories named like a collection id are removed, so anything
        else a deployment keeps in the persist directory stays untouched.
        """
        try:
            if not self.persist_directory.exists():
                return
            for entry in self.persist_directory.iterdir():
                if not entry.is_dir():
                    continue
                try:
                    uuid.UUID(entry.name)
                except ValueError:
                    continue
                shutil.rmtree(entry, ignore_errors=True)
        except Exception as e:
            logger.warning("Could not clean the persist directory: %s", sanitize_for_log(e))

    def clear(self) -> None:
        """Clear all documents from the vector store."""
        try:
            vector_store = self._get_vector_store()
            with self._vector_lock:
                if vector_store is not None:
                    vector_store.delete_collection()
                # The stale index goes before the new collection is created:
                # the new one gets a directory of its own.
                self._remove_stale_index_directories()
                if vector_store is not None:
                    new_store = self._initialize_vector_store()
                    self.vector_store = new_store
                    self._vector_store_local.store = new_store
            with self._cache_lock:
                self._documents = []
                self._doc_ids = set()
                self._doc_positions = {}
            logger.info("Vector store cleared")

        except Exception as e:
            logger.error("Error clearing vector store: %s", sanitize_for_log(e))
            with self._cache_lock:
                self._documents = []
                self._doc_positions = {}

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the vector store.

        Returns:
            Dictionary with store statistics
        """
        try:
            db_count = 0
            cache_count = 0

            with self._cache_lock:
                cache_count = len(self._documents)

            vector_store = self._get_vector_store()
            if vector_store is not None:
                with self._vector_lock:
                    try:
                        db_count = vector_store._collection.count()
                    except Exception:
                        pass

            count = db_count if db_count > 0 else cache_count

            emb_cls = type(self.embeddings).__name__ if self.embeddings is not None else "None"
            if "OpenAIEmbeddings" in emb_cls:
                emb_provider = "openai"
                emb_model = getattr(self.embeddings, "model", "openai")
            elif "FastEmbedEmbeddings" in emb_cls:
                emb_provider = "fastembed"
                emb_model = getattr(self.embeddings, "model_name", "BAAI/bge-small-en-v1.5")
            else:
                emb_provider = "none"
                emb_model = "none"

            return {
                "total_documents": count,
                "db_document_count": db_count,
                "cache_document_count": cache_count,
                "collection_name": self.collection_name,
                "persist_directory": str(self.persist_directory),
                "embedding_model": emb_model,
                "embedding_provider": emb_provider,
            }
        except Exception as e:
            return {"error": str(e), "total_documents": len(self._documents)}

    def delete_by_source(self, source_url: str) -> None:
        """
        Delete all properties from a specific source.

        Args:
            source_url: Source URL to filter by
        """
        try:
            vector_store = self._get_vector_store()
            if vector_store is None:
                return
            with self._vector_lock:
                vector_store.delete(filter={"source_url": source_url})
            logger.info("Deleted properties from source: %s", sanitize_for_log(source_url))

        except Exception as e:
            logger.error("Error deleting by source: %s", sanitize_for_log(e))

    def delete_by_source_type(self, source_type: str) -> None:
        """
        Delete all properties from a specific source type.

        Args:
            source_type: Source type to filter by (csv, excel, url, portal)
        """
        try:
            vector_store = self._get_vector_store()
            if vector_store is None:
                return
            with self._vector_lock:
                vector_store.delete(filter={"source_platform": source_type})
            logger.info("Deleted properties from source_type: %s", sanitize_for_log(source_type))

        except Exception as e:
            logger.error("Error deleting by source_type: %s", sanitize_for_log(e))

    def __repr__(self) -> str:
        stats = self.get_stats()
        return (
            f"<ChromaPropertyStore: {stats.get('total_documents', 0)} documents, "
            f"collection='{self.collection_name}'>"
        )
