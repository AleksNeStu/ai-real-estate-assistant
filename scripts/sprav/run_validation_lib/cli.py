"""
The command line of the SPRAV orchestrator.

The arguments, the role selection and the exit code of the run.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from .models import Role, ValidationStatus
from .orchestrator import SPRAVOrchestrator
from .reporting import generate_markdown_report

if TYPE_CHECKING:
    from collections.abc import Sequence


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="SPRAV - Systematic Pre-Release Acceptance Validation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                              Run full validation
  %(prog)s --quick                      Quick validation (skip slow checks)
  %(prog)s --output sprav-report.md     Save report to file
  %(prog)s --roles qa,architect         Run specific role validations
  %(prog)s --release v1.2.0             Specify release version

Available roles:
  team-lead, architect, qa, analyst, automation, frontend, backend
        """,
    )
    parser.add_argument(
        "--root-dir",
        type=Path,
        default=Path.cwd(),
        help="Root directory of the project (default: current directory)",
    )
    parser.add_argument(
        "--release",
        type=str,
        default="unknown",
        help="Release version being validated",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output file for the report (default: stdout)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Skip slower checks (Docker build, full coverage)",
    )
    parser.add_argument(
        "--roles",
        type=str,
        default=None,
        help="Comma-separated list of roles to run (default: all)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output report as JSON",
    )

    return parser.parse_args(argv)


def main(argv: Sequence[str]) -> int:
    """Main entry point."""
    args = parse_args(argv)

    # Parse roles
    roles = None
    if args.roles:
        role_names = [
            r.strip().lower().replace("-", "_") for r in args.roles.split(",")
        ]
        roles = []
        for name in role_names:
            try:
                roles.append(Role(name))
            except ValueError:
                print(f"Warning: Unknown role '{name}'", file=sys.stderr)

    # Run validation
    orchestrator = SPRAVOrchestrator(
        root_dir=args.root_dir,
        release_version=args.release,
        verbose=args.verbose,
    )

    report = orchestrator.run_all_validations(roles=roles, quick=args.quick)

    # Output report
    if args.json:
        output = json.dumps(
            {
                "release_version": report.release_version,
                "timestamp": report.timestamp,
                "overall_status": report.overall_status.value,
                "passed": report.passed_count,
                "failed": report.failed_count,
                "blockers": report.blocker_count,
                "warnings": report.warning_count,
                "skipped": report.skipped_count,
                "recommendation": report.recommendation,
                "results": [
                    {
                        "name": r.name,
                        "role": r.role.value,
                        "status": r.status.value,
                        "description": r.description,
                        "evidence": r.evidence,
                        "defects": r.defects,
                    }
                    for r in report.results
                ],
            },
            indent=2,
        )
    else:
        output = generate_markdown_report(report)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"Report saved to: {args.output}")
    else:
        print(output)

    # Return exit code based on status
    if report.overall_status == ValidationStatus.BLOCKER:
        return 2
    elif report.overall_status in (ValidationStatus.FAILED, ValidationStatus.WARNING):
        return 1
    return 0
