from fastapi.testclient import TestClient

from api.main import app


def test_health_answers_under_the_api_prefix_without_a_key():
    client = TestClient(app)
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert resp.json()["status"] == "healthy"
