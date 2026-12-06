"""The search applies what the query says and reports it in `parsed`."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document

from api.dependencies import get_vector_store
from api.main import app
from vector_store.chroma_store import ChromaPropertyStore

client = TestClient(app)
HEADERS = {"X-API-Key": "dev-secret-key"}


def _doc(pid: str, city: str) -> Document:
    return Document(
        page_content="flat",
        metadata={"id": pid, "city": city, "price": 500000.0, "listing_type": "sale"},
    )


@pytest.fixture
def store():
    store = MagicMock(spec=ChromaPropertyStore)
    app.dependency_overrides[get_vector_store] = lambda: store
    with patch("api.routers.search.catalogue_city_names", return_value=["Kraków", "Warszawa"]):
        yield store
    app.dependency_overrides.pop(get_vector_store, None)


def test_a_place_outside_the_catalogue_answers_empty(store):
    resp = client.post("/api/v1/search", json={"query": "berlin"}, headers=HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 0
    assert body["results"] == []
    assert body["parsed"]["unmatched_location"] == "Berlin"
    assert body["parsed"]["city"] is None
    store.hybrid_search.assert_not_called()


def test_a_catalogue_city_becomes_a_filter(store):
    store.hybrid_search.return_value = [(_doc("a", "Kraków"), 0.9), (_doc("b", "Kraków"), 0.8)]
    resp = client.post("/api/v1/search", json={"query": "apartment krakow"}, headers=HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    _, kwargs = store.hybrid_search.call_args
    assert kwargs["filters"]["city"] == "Kraków"
    assert kwargs["filters"]["property_type"] == "apartment"
    assert body["parsed"]["city"] == "Kraków"
    assert body["parsed"]["unmatched_location"] is None
    assert all(item["property"]["city"] == "Kraków" for item in body["results"])


def test_price_rooms_and_rent_are_applied(store):
    store.hybrid_search.return_value = []
    resp = client.post(
        "/api/v1/search",
        json={"query": "2 rooms for rent in Warsaw under 4000 zł"},
        headers=HEADERS,
    )
    parsed = resp.json()["parsed"]
    assert parsed == {
        "city": "Warszawa",
        "unmatched_location": None,
        "min_price": None,
        "max_price": 4000.0,
        "rooms": 2.0,
        "property_type": None,
        "listing_type": "rent",
    }
    _, kwargs = store.hybrid_search.call_args
    assert kwargs["filters"]["listing_type"] == "rent"


def test_an_explicit_filter_wins_over_the_text(store):
    store.hybrid_search.return_value = []
    resp = client.post(
        "/api/v1/search",
        json={"query": "berlin flat", "filters": {"city": "Warszawa", "max_price": 1}},
        headers=HEADERS,
    )
    body = resp.json()
    assert body["parsed"]["city"] == "Warszawa"
    assert body["parsed"]["unmatched_location"] is None
    _, kwargs = store.hybrid_search.call_args
    assert kwargs["filters"]["city"] == "Warszawa"


def test_parsed_is_always_present(store):
    store.hybrid_search.return_value = []
    body = client.post("/api/v1/search", json={"query": "quiet"}, headers=HEADERS).json()
    assert set(body["parsed"]) == {
        "city",
        "unmatched_location",
        "min_price",
        "max_price",
        "rooms",
        "property_type",
        "listing_type",
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "x", "limit": 0},
        {"query": "x", "limit": 101},
        {"query": "x", "polygon": [[19.9], [20.0, 50.0], [20.1, 50.1]]},
    ],
)
def test_bounds_are_validated(store, payload):
    assert client.post("/api/v1/search", json=payload, headers=HEADERS).status_code == 422
