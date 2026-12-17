"""Exporting the schema of the application and writing the baseline."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from .constants import CONTRACT_VERSION
from .schemas import load_schema


def _repo_root() -> Path:
    """The root of the repository, found by the apps/api directory it holds."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "apps" / "api").is_dir():
            return candidate
    # The layout is the one the repository has; this keeps the failure loud
    # rather than silent.
    return Path(__file__).resolve().parents[3]


def export_current_schema(current_path: str | None = None) -> dict[str, Any]:
    """The schema of the application, or the one in a file."""
    if current_path:
        return load_schema(current_path)

    # Add apps/api to Python path for imports
    api_dir = _repo_root() / "apps" / "api"
    if str(api_dir) not in sys.path:
        sys.path.insert(0, str(api_dir))

    os.environ.setdefault("ENVIRONMENT", "test")
    os.environ.setdefault("API_ACCESS_KEY", "test-key")
    # Enable JWT auth so ALL conditional routers are included in the schema
    os.environ.setdefault("AUTH_JWT_ENABLED", "true")

    from api.main import app

    return app.openapi()


def write_baseline(baseline_path: str, current_path: str | None = None) -> int:
    """Write the current schema as the baseline the diff compares against.

    The baseline carries the contract version, so the file says which
    contract it describes.
    """
    try:
        schema = export_current_schema(current_path)
    except Exception as e:  # noqa: BLE001 - importing the app can fail in many ways
        print(f"ERROR: Could not export schema from app: {e}")
        print("Provide --current path to pre-exported schema")
        return 1

    schema["x-api-contract-version"] = CONTRACT_VERSION

    target = Path(baseline_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # The baseline is a machine artifact: it is compared by the tool, not read
    # by a person. Written compact, it stays inside the size the repository
    # allows for an added file.
    target.write_text(
        json.dumps(schema, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    print(f"Wrote the baseline to {target} ({len(schema.get('paths', {}))} paths)")
    print("Commit it together with the change that broke the contract.")
    return 0
