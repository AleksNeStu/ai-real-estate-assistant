import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Import app separately to avoid dependency issues in other tests
try:
    from api.main import app

    def test_cors_dev_environment_allows_all_origin_header():
        client = TestClient(app)
        r = client.get("/health", headers={"Origin": "http://localhost:3000"})
        assert r.status_code == 200
        assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
        exposed = (r.headers.get("access-control-expose-headers") or "").lower()
        assert "x-request-id" in exposed

except ImportError:
    # If langchain or other dependencies are missing, skip this test
    def test_cors_dev_environment_allows_all_origin_header():
        pytest.skip("Skipping: langchain dependencies not available")


def test_production_wildcard_cors_fails_during_app_initialization():
    """
    Integration test: Verify that the application fails to initialize
    when ENVIRONMENT=production and CORS_ALLOW_ORIGINS contains wildcard '*'.

    This test ensures the production safety validator is properly wired
    and prevents accidental deployment with overly permissive CORS.
    The validation error is raised during module import (fail-fast behavior).
    """
    # In a process of its own: loading the settings again here would leave a
    # second copy behind, and later tests would patch the one nobody reads.
    result = subprocess.run(
        [sys.executable, "-c", "import config.settings"],
        cwd=Path(__file__).resolve().parents[3],
        env={**os.environ, "ENVIRONMENT": "production", "CORS_ALLOW_ORIGINS": "*"},
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode != 0
    assert "cannot contain wildcard '*'" in result.stderr
