"""
The parts of the SPRAV validation runner.

The CLI (`scripts/sprav/run_validation.py`) is the entry point; the model, the
checks, the orchestrator, the report and the command line live here.
"""

from __future__ import annotations

from .cli import main, parse_args
from .models import Role, SPRAVReport, ValidationResult, ValidationStatus
from .orchestrator import SPRAVOrchestrator
from .reporting import generate_markdown_report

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
