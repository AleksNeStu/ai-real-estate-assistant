"""The private helpers the settings fields and validators share."""

import os
from typing import Optional


def _parse_csv_list(value: Optional[str]) -> list[str]:
    if not value:
        return []
    items = [item.strip() for item in value.split(",")]
    return [item for item in items if item]


def _dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for value in values:
        if value in seen:
            continue
        deduped.append(value)
        seen.add(value)
    return deduped


def _demo_env_flag(name: str) -> bool:
    """Read a demo flag, falling back to DEMO_MODE.

    A deployment that sets DEMO_DATA_MODE, DEMO_LLM_MODE,
    DEMO_API_KEY_BYPASS or DEMO_USER_BYPASS says what it means; one that
    says nothing keeps the old behaviour of DEMO_MODE.
    """
    raw = os.getenv(name)
    if raw is None:
        raw = os.getenv("DEMO_MODE", "false")
    return raw.strip().lower() in {"1", "true", "yes", "on"}
