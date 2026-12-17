"""
SPRAV Orchestrator - Main Validation Runner

Coordinates all validation activities across the SPRAV agent team.
Executes automated checks, aggregates results, and generates reports.

The orchestrator itself lives in `scripts/sprav/run_validation_lib/`: the
model, the checks of every role, the report and the command line. This file
is the entry point and the stable surface of the CLI.

Usage:
    python scripts/sprav/run_validation.py                    # Full validation
    python scripts/sprav/run_validation.py --quick            # Quick validation
    python scripts/sprav/run_validation.py --output report.md # Custom output
    python scripts/sprav/run_validation.py --roles qa,arch    # Specific roles only

Exit codes:
    0 - All validations passed (GO)
    1 - Some validations failed (NO-GO)
    2 - Critical blocker found (NO-GO)
"""

from __future__ import annotations

import sys
from pathlib import Path

# The parts live next to this script; they are imported by their plain name,
# so the directory has to be importable however the CLI was started.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from run_validation_lib import (  # noqa: E402
    Role,
    SPRAVOrchestrator,
    SPRAVReport,
    ValidationResult,
    ValidationStatus,
    generate_markdown_report,
    main,
    parse_args,
)

__all__ = [
    "Role",
    "SPRAVOrchestrator",
    "SPRAVReport",
    "ValidationResult",
    "ValidationStatus",
    "generate_markdown_report",
    "main",
    "parse_args",
]

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
