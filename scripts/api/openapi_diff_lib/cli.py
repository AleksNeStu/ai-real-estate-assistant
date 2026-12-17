"""The command: compare the current schema with the baseline and report."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .comparison import compare_specs
from .constants import BREAKING, COMPATIBLE
from .exporting import export_current_schema, write_baseline
from .models import Change
from .schemas import load_schema


def _write_step_summary(breaking: list[Change]) -> None:
    """The breaking changes as a summary on the pull request."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = ["### API contract", "", f"**{len(breaking)} breaking change(s)**", ""]
    for change in breaking:
        lines.append(f"- `{change.location}` - {change.message}")
        lines.append(f"  - consumer impact: {change.impact}")
    lines.append("")
    lines.append("Accept the change on purpose with:")
    lines.append("")
    lines.append("```")
    lines.append("python scripts/api/openapi_diff.py --update-baseline")
    lines.append("```")
    with open(summary_path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def run(args: Any) -> int:
    """The body of the command, with the arguments already parsed."""
    baseline_path = args.baseline

    if args.update_baseline:
        return write_baseline(baseline_path, args.current)

    if not Path(baseline_path).exists():
        print(f"ERROR: Baseline schema not found: {baseline_path}")
        print("Run: python scripts/api/openapi_diff.py --update-baseline")
        return 1

    if args.current:
        current_schema = load_schema(args.current)
    else:
        # Try to export from running app
        print("INFO: No --current specified, attempting to export from app...")
        try:
            current_schema = export_current_schema()
        except Exception as e:  # noqa: BLE001 - importing the app can fail in many ways
            print(f"ERROR: Could not export schema from app: {e}")
            print("Provide --current path to pre-exported schema")
            return 1

    baseline_schema = load_schema(baseline_path)

    changes = compare_specs(baseline_schema, current_schema)
    breaking = [change for change in changes if change.severity == BREAKING]
    compatible = [change for change in changes if change.severity == COMPATIBLE]

    if breaking:
        print(f"\n[FAIL] Found {len(breaking)} breaking change(s):\n")
        for change in breaking:
            print(change.render())
            if os.getenv("GITHUB_ACTIONS"):
                print(change.annotation())
        print(
            "\nTo accept these changes intentionally, update the baseline:\n"
            "  python scripts/api/openapi_diff.py --update-baseline"
        )
        _write_step_summary(breaking)
        return 1

    if compatible and args.strict:
        print(f"\n[FAIL] Found {len(compatible)} compatible change(s) (--strict):\n")
        for change in compatible:
            print(change.render())
        return 1

    print("\n[PASS] No breaking changes detected. API contract is stable.")
    if compatible:
        print(f"[INFO] Compatible changes: {len(compatible)}")
        for change in compatible:
            print(f"  + {change.location} - {change.message}")
    else:
        print("[INFO] The contract is identical to the baseline.")

    return 0
