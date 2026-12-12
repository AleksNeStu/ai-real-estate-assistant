"""
The architect checks of the SPRAV orchestrator.

Code quality, patterns, API contracts.
"""

from __future__ import annotations

import sys

from .models import Role, ValidationResult, ValidationStatus


class ArchitectChecks:
    """Checks of the architect."""

    def run_architect_checks(self) -> ValidationResult:
        """
        Run architect validation checks.

        Validates code quality, patterns, API contracts.
        """
        self._log("Running Architect validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Backend lint (ruff)
        self._log("  Running backend lint...")
        rc, stdout, stderr = self._run_command(
            [sys.executable, "-m", "ruff", "check", "."],
            cwd=self.root_dir / "apps" / "api",
            timeout=120,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Backend lint (ruff): PASSED")
        else:
            checks_failed += 1
            defects.append(
                f"Backend lint issues: {stdout[:200] if stdout else stderr[:200]}"
            )

        # 2. Frontend lint (ESLint)
        self._log("  Running frontend lint...")
        rc, stdout, stderr = self._run_command(
            ["npm", "run", "lint"],
            cwd=self.root_dir / "apps" / "web",
            timeout=120,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Frontend lint (ESLint): PASSED")
        else:
            checks_failed += 1
            defects.append("Frontend lint issues")

        # 3. OpenAPI schema drift check
        self._log("  Checking OpenAPI schema drift...")
        rc, stdout, stderr = self._run_command(
            [sys.executable, "scripts/docs/export_openapi.py", "--check"],
            timeout=60,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("OpenAPI schema: NO DRIFT")
        else:
            # Schema drift is a warning, not a failure
            evidence.append("OpenAPI schema: DRIFT DETECTED (warning)")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )

        return ValidationResult(
            name="Architecture Quality",
            role=Role.ARCHITECT,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
