"""The parts of the OpenAPI contract gate.

The entry point that the pipeline runs is `scripts/api/openapi_diff.py`; the
comparison itself lives in this package.
"""

from __future__ import annotations

from .cli import run
from .comparison import compare_specs, diff_paths
from .constants import (
    BREAKING,
    COMPATIBLE,
    CONTEXT_REQUEST,
    CONTEXT_RESPONSE,
    CONTEXT_UNKNOWN,
    CONTRACT_VERSION,
    MAX_DEPTH,
)
from .exporting import export_current_schema, write_baseline
from .models import Change
from .schemas import (
    accepts_null,
    enum_values,
    load_schema,
    resolve_ref,
    type_signature,
)

__all__ = [
    "BREAKING",
    "COMPATIBLE",
    "CONTEXT_REQUEST",
    "CONTEXT_RESPONSE",
    "CONTEXT_UNKNOWN",
    "CONTRACT_VERSION",
    "MAX_DEPTH",
    "Change",
    "accepts_null",
    "compare_specs",
    "diff_paths",
    "enum_values",
    "export_current_schema",
    "load_schema",
    "resolve_ref",
    "run",
    "type_signature",
    "write_baseline",
]
