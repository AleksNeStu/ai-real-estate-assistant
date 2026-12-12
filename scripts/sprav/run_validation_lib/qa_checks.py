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
        if coverage_file.exists():
            try:
                with open(coverage_file) as f:
                    data = json.load(f)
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
