"""The embedding model and the collection the store reads and writes."""

import logging
import os
import platform
from typing import Optional, cast

from langchain_core.embeddings import Embeddings

from core.security_utils import sanitize_for_log

from . import runtime
from .base import ChromaStoreBase
from .runtime import Chroma

logger = logging.getLogger(__name__)


class EmbeddingsMixin(ChromaStoreBase):
    """The embedding model and the collection behind the store."""

    def _get_vector_store(self) -> Optional[Chroma]:
        store = getattr(self._vector_store_local, "store", None)
        return store if store is not None else self.vector_store

    def _create_embeddings(_self, model_name: str) -> Optional[Embeddings]:
        try:
            is_windows = platform.system().lower() == "windows"
            force_fastembed = (
                os.getenv("CHROMA_FORCE_FASTEMBED") == "1" or os.getenv("FORCE_FASTEMBED") == "1"
            )
            fastembed_embeddings = runtime._load_fastembed_embeddings()
            if fastembed_embeddings is not None and not is_windows:
                return cast(Embeddings, fastembed_embeddings(model_name=model_name))
            if fastembed_embeddings is not None and is_windows and force_fastembed:
                return cast(Embeddings, fastembed_embeddings(model_name=model_name))
            if fastembed_embeddings is not None and is_windows:
                logger.warning(
                    "FastEmbed is disabled on Windows for stability. "
                    "Set CHROMA_FORCE_FASTEMBED=1 to force enable."
                )
        except Exception as e:
            logger.warning("FastEmbed initialization failed: %s", sanitize_for_log(e))

        try:
            settings = runtime.store_settings()
            if settings.openai_api_key:
                from langchain_openai import OpenAIEmbeddings

                return cast(Embeddings, OpenAIEmbeddings())
        except Exception as e:
            logger.warning("OpenAI embeddings unavailable: %s", sanitize_for_log(e))

        return None

    def _initialize_vector_store(self) -> Optional[Chroma]:
        """Initialize or load existing ChromaDB vector store."""
        chroma = runtime.chroma_class()
        if chroma is None:
            logger.warning("Chroma is unavailable; vector store features are disabled")
            return None
        if self.embeddings is None:
            logger.warning("Embeddings unavailable; vector store features are disabled")
            return None

        try:
            client_settings = None
            chroma_settings = runtime.chroma_settings_class()
            if chroma_settings is not None:
                client_settings = chroma_settings(anonymized_telemetry=False)

            force_persist = os.getenv("CHROMA_FORCE_PERSIST") == "1"
            settings = runtime.store_settings()
            use_persist = force_persist or bool(settings.vector_persist_enabled)

            # The client is replaced at runtime, so the instance it builds is
            # only known to be a Chroma by the contract of the factory.
            vector_store: Chroma

            if use_persist:
                vector_store = chroma(
                    collection_name=self.collection_name,
                    embedding_function=self.embeddings,
                    persist_directory=str(self.persist_directory),
                    client_settings=client_settings,
                )

                # Check if collection has any documents
                try:
                    collection_stats = vector_store._collection.count()
                    logger.info(
                        "Loaded existing ChromaDB collection with %s documents",
                        sanitize_for_log(collection_stats),
                    )
                except Exception as e:
                    logger.warning("Could not get collection stats: %s", sanitize_for_log(e))

                # Removed blocking ID loading loop for performance
                return vector_store
            else:
                # Directly use in-memory on platforms where persistence is disabled
                vector_store = chroma(
                    collection_name=self.collection_name,
                    embedding_function=self.embeddings,
                )
                logger.info(
                    "Using in-memory Chroma vector store (persistence disabled for this platform)"
                )
                logger.warning("Persistent vector store unavailable; using in-memory store")
                return vector_store

        except BaseException as e:
            logger.warning("Persistent Chroma init failed: %s", sanitize_for_log(e))

            # Fallback: in-memory Chroma (no persistence)
            try:
                vector_store = chroma(
                    collection_name=self.collection_name,
                    embedding_function=self.embeddings,
                )
                logger.info("Initialized in-memory Chroma vector store (no persistence)")
                logger.warning("Persistent vector store unavailable; using in-memory store")
                return vector_store
            except BaseException as e2:
                logger.error("In-memory Chroma init failed: %s", sanitize_for_log(e2))
                raise
