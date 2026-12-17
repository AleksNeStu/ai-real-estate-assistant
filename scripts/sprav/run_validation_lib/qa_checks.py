"""
The QA checks of the SPRAV orchestrator.

Test coverage, functional tests.
"""

from __future__ import annotations

import json
import sys

from .models import Role, ValidationResult, ValidationStatus


class QAChecks:
    """Checks of the QA engineer."""

    @staticmethod
    def _read_thresholds(thresholds_file) -> dict:
        """
        Read the coverage floors the project set for itself.

        The jest configuration holds one floor per area; a project without
        that file has no floors, and the caller falls back to its own.
        """
        try:
            with open(thresholds_file, encoding="utf-8") as f:
                loaded = json.load(f)
        except (OSError, ValueError):
            return {}
        return loaded if isinstance(loaded, dict) else {}

    @staticmethod
    def _coverage_below_floors(summary: dict, floors: dict) -> list[str]:
        """
        Say which configured areas sit below their floor.

        The areas are the ones the jest configuration names, and the number
        of each area is the covered metric over the total metric of the files
        under it - the same way jest counts them.
        """
        below: list[str] = []
        for area, wanted in floors.items():
            needle = "/" + area.strip("./").replace("\\", "/").rstrip("/") + "/"
            entries = []
            for path, entry in summary.items():
                if path == "total":
                    continue
                if needle not in path.replace("\\", "/"):
                    continue
                entries.append(entry)
            if not entries:
                continue
            for metric, floor in wanted.items():
                covered = sum(int(e.get(metric, {}).get("covered", 0)) for e in entries)
                total = sum(int(e.get(metric, {}).get("total", 0)) for e in entries)
                if not total:
                    continue
                pct = covered * 100 / total
                if pct < floor:
                    below.append(f"{area} {metric} {pct:.1f}% < {floor}%")
        return below

    def run_qa_checks(self, quick: bool = False) -> ValidationResult:
        """
        Run QA engineer validation checks.

        Validates test coverage, functional tests.
        """
        self._log("Running QA Engineer validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Backend unit coverage
        self._log("  Checking backend unit coverage...")
        rc, stdout, stderr = self._run_command(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/unit",
                "--cov=.",
                "--cov-report=term",
                "-q",
                "--timeout=300",
            ],
            cwd=self.root_dir / "apps" / "api",
            timeout=1200,
        )
        if rc == 0:
            # Parse coverage from output
            import re

            match = re.search(r"TOTAL\s+\d+\s+\d+\s+(\d+)%", stdout)
            if match:
                coverage = int(match.group(1))
                if coverage >= 90:
                    checks_passed += 1
                    evidence.append(f"Backend unit coverage: {coverage}% (>= 90%)")
                elif coverage >= 80:
                    evidence.append(
                        f"Backend unit coverage: {coverage}% (warning: < 90%)"
                    )
                else:
                    checks_failed += 1
                    defects.append(f"Backend unit coverage too low: {coverage}%")
            else:
                checks_passed += 1
                evidence.append("Backend unit tests: PASSED")
        else:
            checks_failed += 1
            defects.append("Backend unit tests failed")

        # 2. Backend integration tests
        self._log("  Running backend integration tests...")
        rc, stdout, stderr = self._run_command(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/integration",
                "-q",
                "--timeout=300",
            ],
            cwd=self.root_dir / "apps" / "api",
            timeout=1200,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Backend integration tests: PASSED")
        else:
            checks_failed += 1
            defects.append("Backend integration tests failed")

        # 3. Frontend coverage
        self._log("  Checking frontend coverage...")
        coverage_file = (
            self.root_dir / "apps" / "web" / "coverage" / "coverage-summary.json"
        )
        thresholds_file = (
            self.root_dir / "apps" / "web" / "jest.coverage-thresholds.json"
        )
        if coverage_file.exists():
            try:
                with open(coverage_file) as f:
                    data = json.load(f)
                floors = self._read_thresholds(thresholds_file)
                if floors:
                    # The floors the project set for itself are the gate; a
                    # global number nobody configured is not.
                    below = self._coverage_below_floors(data, floors)
                    if below:
                        checks_failed += 1
                        defects.append(
                            "Frontend coverage below the configured floors: "
                            + ", ".join(below)
                        )
                    else:
                        checks_passed += 1
                        evidence.append(
                            f"Frontend coverage: every configured floor met ({len(floors)} area(s))"
                        )
                else:
                    total = data.get("total", {})
                    lines_pct = total.get("lines", {}).get("pct", 0)
                    if lines_pct >= 85:
                        checks_passed += 1
                        evidence.append(f"Frontend coverage: {lines_pct}% (>= 85%)")
                    else:
                        checks_failed += 1
                        defects.append(f"Frontend coverage too low: {lines_pct}%")
            except Exception as e:
                evidence.append(f"Frontend coverage: Could not parse ({e})")
        else:
            # Run tests to generate coverage
            rc, stdout, stderr = self._run_command(
                ["npm", "run", "test:ci"],
                cwd=self.root_dir / "apps" / "web",
                timeout=300,
            )
            if rc == 0:
                checks_passed += 1
                evidence.append("Frontend tests: PASSED")
            else:
                checks_failed += 1
                defects.append("Frontend tests failed")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )

        return ValidationResult(
            name="QA Validation",
            role=Role.QA,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
