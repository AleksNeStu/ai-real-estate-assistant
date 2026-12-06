"""A store that fails is not an empty catalogue, and a failed start is retried."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api import dependencies
from api.dependencies import get_vector_store
from api.main import app


def test_a_failed_start_is_not_cached():
    get_vector_store.cache_clear()
    good = MagicMock()
    with patch.object(dependencies, "ChromaPropertyStore", side_effect=[RuntimeError("x"), good]):
        assert get_vector_store() is None
        assert get_vector_store() is good
        assert get_vector_store() is good
    get_vector_store.cache_clear()


def test_a_failing_store_answers_503_not_an_empty_list():
    store = MagicMock()
    store.search_by_metadata.side_effect = RuntimeError("chroma down")
    app.dependency_overrides[get_vector_store] = lambda: store
    try:
        resp = TestClient(app).get("/api/v1/properties", headers={"X-API-Key": "dev-secret-key"})
        assert resp.status_code == 503
    finally:
        app.dependency_overrides.pop(get_vector_store, None)
