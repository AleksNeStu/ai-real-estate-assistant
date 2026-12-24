"""Writing and reading the catalogue of listings."""

import logging
from concurrent.futures import Future
from typing import Any, Dict, List, Mapping, Sequence, Set, Tuple, Union, cast

from langchain_core.documents import Document

from core.security_utils import sanitize_for_log
from data.schemas import Property, PropertyCollection

from . import runtime
from .base import ChromaStoreBase
from .errors import VectorStoreUnavailable, VectorStoreWriteError

logger = logging.getLogger(__name__)


class CollectionMixin(ChromaStoreBase):
    """The catalogue of listings the store holds."""

    def get_properties_by_ids(self, property_ids: List[str]) -> List[Document]:
        """
        Retrieve specific properties by their IDs.

        Args:
            property_ids: List of property IDs to retrieve

        Returns:
            List of Documents
        """
        vector_store = self._get_vector_store()
        if not vector_store:
            # Fallback to cache
            with self._cache_lock:
                return [
                    doc for doc in self._documents if str(doc.metadata.get("id")) in property_ids
                ]

        try:
            # Fetch from Chroma
            results = vector_store._collection.get(
                ids=property_ids,
                include=["documents", "metadatas"],  # type: ignore[list-item]
            )

            documents = []
            if results and results["ids"]:
                for i, _doc_id in enumerate(results["ids"]):
                    # Handle potential missing data
                    content = results["documents"][i] if results["documents"] else ""
                    metadata = results["metadatas"][i] if results["metadatas"] else {}

                    documents.append(Document(page_content=content, metadata=metadata))

            return documents
        except Exception as e:
            logger.error("Error retrieving properties by IDs: %s", sanitize_for_log(e))
            # The cache is what the store falls back to when the collection
            # is not there at all, so it is what it falls back to when the
            # collection fails. A cache that answers is the truth the store
            # holds; a cache that cannot answer means the catalogue could
            # not be read, and that is not the same answer as an empty
            # catalogue.
            with self._cache_lock:
                cached = [
                    doc for doc in self._documents if str(doc.metadata.get("id")) in property_ids
                ]
            if cached:
                return cached
            raise VectorStoreUnavailable(
                f"the catalogue could not be read: {sanitize_for_log(e)}"
            ) from e

    def add_properties(
        self, properties: List[Property], batch_size: int = 100, refresh: bool = False
    ) -> int:
        """
        Add properties to the vector store.

        Args:
            properties: List of Property instances
            batch_size: Number of properties to process at once
            refresh: When True, a listing the store already holds is written
                again under its own id - the newer listing of a listing of
                record replaces the one that was there. The number that comes
                back is the number of listings this store took into its cache,
                so a listing that was already in the cache is not counted as
                a new one.

        Returns:
            Number of properties added
        """
        # Convert all to documents first
        documents: List[Document] = []
        for prop in properties:
            try:
                doc = self.property_to_document(prop)
                documents.append(doc)
            except Exception as e:
                logger.warning(
                    "Skipping property %s: %s", sanitize_for_log(prop.id), sanitize_for_log(e)
                )
                continue

        if not documents:
            logger.warning("No valid documents to add")
            return 0

        # One listing is one id. A listing that came in twice is one listing,
        # and the first one of the two is the listing - the register reads its
        # sales most recent first.
        batch_items: List[Tuple[Document, str]] = []
        seen: Set[str] = set()
        for index, doc in enumerate(documents):
            # The catalogue is keyed by the id of the listing. A listing that
            # carries no id of its own is keyed by the name the collection
            # gives it, so two listings without an id are one listing - and
            # the first one of them is the listing. A key that is empty is no
            # key at all, so a listing that somehow carries none is keyed by
            # its place in the batch.
            doc_id = str(doc.metadata.get("id", "")) or f"doc-{index}"
            if doc_id in seen:
                continue
            seen.add(doc_id)
            batch_items.append((doc, doc_id))

        vector_store = self._get_vector_store()

        # If vector store is unavailable, keep documents in fallback cache only
        if vector_store is None:
            total_cached = 0
            with self._cache_lock:
                for doc, doc_id in batch_items:
                    if doc_id and doc_id in self._doc_ids:
                        if refresh:
                            self._replace_cached_document(doc_id, doc)
                        continue
                    self._documents.append(doc)
                    if doc_id:
                        self._doc_ids.add(doc_id)
                        self._doc_positions[doc_id] = len(self._documents) - 1
                    total_cached += 1
            logger.info(
                "Vector store disabled; cached %s properties in memory",
                sanitize_for_log(total_cached),
            )
            return total_cached

        # Add documents in batches
        total_cached = 0
        total_indexed = 0
        # The batches that did not reach the collection, and the listings
        # they carried. A batch that fails is not a batch that did not
        # happen: the caller has to be told that the catalogue is missing
        # them.
        failed_batches: List[int] = []
        failed_listings = 0
        total_batches = 0
        for i in range(0, len(batch_items), batch_size):
            batch = batch_items[i : i + batch_size]
            batch_docs = [doc for doc, _ in batch]
            batch_ids = [doc_id for _, doc_id in batch]

            # A listing of record is written to the collection first. The
            # cache takes the newer listing only once the collection holds
            # it, so the two never say different things about the price of
            # the same listing.
            pending: List[Tuple[str, Document]] = []

            with self._cache_lock:
                for doc, doc_id in batch:
                    if doc_id and doc_id in self._doc_ids:
                        if refresh:
                            pending.append((doc_id, doc))
                        continue
                    self._documents.append(doc)
                    if doc_id:
                        self._doc_ids.add(doc_id)
                        self._doc_positions[doc_id] = len(self._documents) - 1
                    total_cached += 1

            # 1. Filter duplicates (check against DB). A source of record
            # writes its listings again under their own id, so nothing is
            # filtered out - the newer listing takes the place of the one
            # that was there.
            if not refresh:
                try:
                    if vector_store:
                        existing = vector_store._collection.get(ids=batch_ids, include=[])
                        existing_ids = set(existing.get("ids", []))

                        new_batch = []
                        new_ids = []
                        for doc, doc_id in batch:
                            if doc_id not in existing_ids:
                                new_batch.append(doc)
                                new_ids.append(doc_id)

                        if not new_batch:
                            continue

                        batch_docs = new_batch
                        batch_ids = new_ids
                except Exception as e:
                    logger.warning("Error checking duplicates: %s", sanitize_for_log(e))

            # The batch is written from here on, so it counts as one.
            total_batches += 1

            try:
                # 2. Generate Embeddings (CPU/Network) - WITHOUT LOCK
                texts = [d.page_content for d in batch_docs]
                metadatas = [d.metadata for d in batch_docs]

                embeddings = None
                if self.embeddings:
                    embeddings = self.embeddings.embed_documents(texts)

                # 3. Write to DB - WITH LOCK
                with self._vector_lock:
                    if embeddings:
                        EmbeddingVector = Union[Sequence[float], Sequence[int]]
                        embeddings_for_chroma: List[EmbeddingVector] = []
                        for vec in embeddings:
                            embeddings_for_chroma.append(vec)

                        MetadataValue = Union[str, int, float, bool, None]

                        def _sanitize_metadata(md: Dict[str, Any]) -> Dict[str, Any]:
                            sanitized: Dict[str, Any] = {}
                            for key, value in md.items():
                                if isinstance(value, (str, int, float, bool)) or value is None:
                                    sanitized[str(key)] = value
                                else:
                                    sanitized[str(key)] = str(value)
                            return sanitized

                        metadatas_for_chroma: List[Mapping[str, MetadataValue]] = []
                        for md in metadatas:
                            metadatas_for_chroma.append(_sanitize_metadata(md))

                        # Direct add to collection to avoid re-embedding
                        if refresh:
                            # A listing of record: the newer listing is
                            # written under the id of the one the store
                            # holds, so the store carries the data that came
                            # in and not the data that was there.
                            vector_store._collection.upsert(
                                ids=batch_ids,
                                embeddings=embeddings_for_chroma,
                                metadatas=cast(Any, metadatas_for_chroma),
                                documents=texts,
                            )
                        else:
                            vector_store._collection.add(
                                ids=batch_ids,
                                embeddings=embeddings_for_chroma,
                                metadatas=cast(Any, metadatas_for_chroma),
                                documents=texts,
                            )
                    else:
                        # Fallback if no embeddings (rare). The write of the
                        # collection is an upsert, so a listing of record
                        # takes the place of the listing that was there in
                        # one write: the listing is not taken away and then
                        # put back, so a write that fails leaves the listing
                        # that was there where it was.
                        vector_store.add_documents(batch_docs, ids=batch_ids)

                # Update local cache for fallback search (if we want to keep it sync)
                # Note: We don't load initial docs, so this cache is partial.
                # Moved to before embedding to allow search during indexing
                # with self._cache_lock:
                #    self._documents.extend(batch)

                total_indexed += len(batch_docs)
                logger.info(
                    "Added batch %s: %s properties",
                    sanitize_for_log(i // batch_size + 1),
                    len(batch_docs),
                )

            except Exception as e:
                logger.error("Error adding batch: %s", sanitize_for_log(e))
                # The write failed, so the cache keeps the listing it had: a
                # listing of record is not refreshed in the cache before the
                # collection carries it. The next sync writes it again.
                failed_batches.append(i // batch_size + 1)
                failed_listings += len(batch_docs)
                continue

            # The collection holds the batch, so the cache takes the newer
            # listing of a source of record.
            if pending:
                with self._cache_lock:
                    for doc_id, doc in pending:
                        self._replace_cached_document(doc_id, doc)

        if total_indexed > 0:
            logger.info(
                "Total properties added to vector store: %s", sanitize_for_log(total_indexed)
            )

        if failed_batches:
            # The write landed only in part, and a write that landed in part
            # is a failure of the catalogue - not a catalogue that holds
            # what was not written. The caller is told, and the next sync
            # writes the rest again.
            raise VectorStoreWriteError(
                f"the catalogue could not be written: {len(failed_batches)} of "
                f"{total_batches} batches failed ({failed_listings} listings did not land)"
            )

        return total_cached

    def remove_properties(self, property_ids: List[str]) -> None:
        """Take listings out of the store, by their ids."""
        gone = set(property_ids)
        if not gone:
            return
        vector_store = self._get_vector_store()
        if vector_store is not None:
            try:
                with self._vector_lock:
                    vector_store._collection.delete(ids=sorted(gone))
            except Exception as e:
                logger.error("Error removing listings: %s", sanitize_for_log(e))
                raise VectorStoreWriteError(f"{len(gone)} listings could not be removed") from e
        with self._cache_lock:
            self._documents = [
                doc for doc in self._documents if str(doc.metadata.get("id", "")) not in gone
            ]
            self._doc_ids -= gone
            self._doc_positions = {
                str(doc.metadata.get("id", "")): at for at, doc in enumerate(self._documents)
            }

    def _replace_cached_document(self, doc_id: str, doc: Document) -> None:
        """Replace the cached copy of a listing the store already holds.

        The cache is what the store falls back to when the collection is
        unavailable, so a listing that was refreshed has to be refreshed in
        it too: a cache that kept the old listing would offer a price the
        source no longer publishes.
        """
        position = self._doc_positions.get(doc_id)
        if position is not None and (
            position >= len(self._documents)
            or str(self._documents[position].metadata.get("id", "")) != doc_id
        ):
            # The place the index names is not this listing any more.
            position = None
        if position is None:
            # A listing that was put in the cache by another road: it is
            # found by its id, and its place is remembered for next time.
            for index, cached in enumerate(self._documents):
                if str(cached.metadata.get("id", "")) == doc_id:
                    position = index
                    self._doc_positions[doc_id] = index
                    break
        if position is None or position >= len(self._documents):
            return
        self._documents[position] = doc

    def add_property_collection(
        self,
        collection: PropertyCollection,
        replace_existing: bool = False,
        batch_size: int = 100,
    ) -> int:
        """
        Add a PropertyCollection to the vector store.

        Args:
            collection: PropertyCollection instance
            replace_existing: Whether to clear existing data first

        Returns:
            Number of properties added
        """
        if replace_existing:
            self.clear()

        return self.add_properties(collection.properties, batch_size=batch_size)

    def add_property_collection_async(
        self,
        collection: PropertyCollection,
        replace_existing: bool = False,
        batch_size: int = 100,
    ) -> Future[int]:
        """
        Add a PropertyCollection in a background thread.

        Returns:
            Future that resolves to the number of properties added.
        """
        if self._index_future is not None and not self._index_future.done():
            return self._index_future

        def _work() -> int:
            self._indexing_event.set()
            try:
                self._vector_store_local.store = self.vector_store
                chroma = runtime.chroma_class()
                if chroma is not None and isinstance(self.vector_store, chroma):
                    self._vector_store_local.store = self._initialize_vector_store()
                return self.add_property_collection(
                    collection,
                    replace_existing=replace_existing,
                    batch_size=batch_size,
                )
            finally:
                self._indexing_event.clear()

        executor = runtime._get_indexing_executor()
        self._index_future = executor.submit(_work)
        return self._index_future
