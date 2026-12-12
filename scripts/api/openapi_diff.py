"""The public API contract gate (Task #97 wrote the check, Task #100 made it a gate).

The script exports the OpenAPI schema of the application and compares it with
the committed baseline - `docs/api-v1-baseline.json` - and tells the caller
whether the contract of the API broke.

Two kinds of difference:

* **Breaking** - a consumer of the API would notice. A field was removed or
  renamed, a field changed its type, a field changed whether it is required, a
  new field appeared and is required, an endpoint, a method or a response
  disappeared, a parameter changed.
* **Compatible** - a consumer would not notice. A new endpoint, a new optional
  field, a new response field, a new optional parameter.

The baseline is the contract that was published. Changing it is a deliberate
act, done with the command the failure message names:

    python scripts/api/openapi_diff.py --update-baseline

Usage:
    python scripts/api/openapi_diff.py [--baseline PATH] [--current PATH] [--strict]
    python scripts/api/openapi_diff.py --update-baseline
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

# The comparison lives in the package next to this script. The directory is
# put on the path so that the script works both when it is run as a command
# and when it is loaded as a module from a test.
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

# The package is loaded by name rather than by an import statement, because
# the statement would sit below the path setup above.
_lib = importlib.import_module("openapi_diff_lib")

BREAKING = _lib.BREAKING
COMPATIBLE = _lib.COMPATIBLE
CONTRACT_VERSION = _lib.CONTRACT_VERSION
CONTEXT_REQUEST = _lib.CONTEXT_REQUEST
CONTEXT_RESPONSE = _lib.CONTEXT_RESPONSE
CONTEXT_UNKNOWN = _lib.CONTEXT_UNKNOWN
MAX_DEPTH = _lib.MAX_DEPTH
Change = _lib.Change
accepts_null = _lib.accepts_null
compare_specs = _lib.compare_specs
diff_paths = _lib.diff_paths
enum_values = _lib.enum_values
export_current_schema = _lib.export_current_schema
load_schema = _lib.load_schema
resolve_ref = _lib.resolve_ref
run = _lib.run
type_signature = _lib.type_signature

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
    "main",
    "resolve_ref",
    "type_signature",
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="OpenAPI schema diff for breaking changes"
    )
    parser.add_argument(
        "--baseline",
        default="docs/api-v1-baseline.json",
        help="Path to baseline schema",
    )
    parser.add_argument(
        "--current",
        default=None,
        help="Path to current schema (default: export from running app)",
    )
    parser.add_argument(
        "--generate-baseline",
        "--update-baseline",
        dest="update_baseline",
        action="store_true",
        help="Write the current schema as the baseline and exit",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat compatible changes as errors as well",
    )
    args = parser.parse_args()

    return run(args)


if __name__ == "__main__":
    sys.exit(main())
