"""The embedding model is loaded by the first text, not by opening the store."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock, patch

import pytest

from api import dependencies
from vector_store.chroma_store import ChromaPropertyStore
from vector_store.chroma_store.embeddings import OnDemandFastEmbedEmbeddings


def test_opening_and_counting_the_store_loads_no_model(tmp_path, monkeypatch):
    monkeypatch.setenv("CHROMA_FORCE_FASTEMBED", "1")
    monkeypatch.setenv("CHROMA_FORCE_PERSIST", "1")
    model = MagicMock()
    model.embed_query.return_value = [0.1] * 384
    with patch("vector_store.chroma_store._FastEmbedEmbeddings", return_value=model) as embedder:
        store = ChromaPropertyStore(persist_directory=str(tmp_path / "chroma"))
        stats = store.get_stats()
        assert stats["embedding_provider"] == "fastembed"
        assert stats["db_document_count"] == 0
        embedder.assert_not_called()

        store.search("two rooms")
        embedder.assert_called_once()


def test_concurrent_texts_share_one_model():
    built = []

    def build():
        time.sleep(0.05)
        model = MagicMock()
        model.embed_query.return_value = [1.0]
        built.append(model)
        return model

    embeddings = OnDemandFastEmbedEmbeddings("m", build)
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(embeddings.embed_query, "abcd")) == [[1.0]] * 4
    assert len(built) == 1


def test_a_load_that_failed_is_tried_again():
    model = MagicMock()
    model.embed_documents.return_value = [[1.0]]
    build = MagicMock(side_effect=[OSError("offline"), model])
    embeddings = OnDemandFastEmbedEmbeddings("m", build)
    with pytest.raises(OSError):
        embeddings.embed_documents(["a"])
    assert embeddings.embed_documents(["a"]) == [[1.0]]


def test_the_first_requests_open_one_store(monkeypatch):
    gate = threading.Barrier(4)
    opened = []

    def open_store(**_kwargs):
        time.sleep(0.05)
        opened.append(object())
        return opened[-1]

    monkeypatch.setattr(dependencies, "ChromaPropertyStore", open_store)
    monkeypatch.setattr(dependencies, "_vector_store_instance", None)

    def request(_):
        gate.wait()
        return dependencies.get_vector_store()

    with ThreadPoolExecutor(4) as pool:
        stores = list(pool.map(request, range(4)))
    assert len(opened) == 1
    assert len(set(map(id, stores))) == 1
