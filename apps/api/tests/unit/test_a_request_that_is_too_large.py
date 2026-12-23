"""A request over the limit is refused with a reason, before it is read."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.middleware.request_size import RequestSizeLimitMiddleware

MEGABYTE = 1024 * 1024


@pytest.fixture
def client():
    app = FastAPI()
    app.add_middleware(RequestSizeLimitMiddleware, max_body_size_mb=1, max_upload_size_mb=2)

    @app.post("/thing")
    async def thing():
        return {"read": True}

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    "sent, limit",
    [
        ({"files": {"file": ("a.jpg", b"0" * 2 * MEGABYTE)}}, 2),
        ({"content": b"0" * (MEGABYTE + 1)}, 1),
    ],
)
def test_it_is_told_the_limit(client, sent, limit):
    answer = client.post("/thing", **sent)

    assert answer.status_code == 413
    assert answer.json()["detail"] == {
        "code": "request_too_large",
        "message": f"Request too large. Maximum size is {limit}MB.",
    }


def test_a_file_may_be_larger_than_a_text(client):
    upload = client.post("/thing", files={"file": ("a.jpg", b"0" * (MEGABYTE + 1))})

    assert (upload.status_code, upload.json()) == (200, {"read": True})
