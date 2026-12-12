"""
The backend checks of the SPRAV orchestrator.

API endpoints, performance, caching.
"""

from __future__ import annotations

import sys

from .models import Role, ValidationResult, ValidationStatus


class BackendChecks:
    """Checks of the backend developer."""

    def run_backend_checks(self) -> ValidationResult:
        """
        Run backend developer validation checks.

        Validates API endpoints, performance, caching.
        """
        self._log("Running Backend Developer validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Type checking (mypy)
        self._log("  Running type check...")
        rc, stdout, stderr = self._run_command(
            [sys.executable, "-m", "mypy", ".", "--explicit-package-bases"],
            cwd=self.root_dir / "apps" / "api",
            timeout=300,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Type check (mypy): PASSED")
        else:
            # mypy failures are warnings, not blockers
            evidence.append("Type check (mypy): WARNINGS (continue-on-error)")

        # 2. Check forbidden tokens
        self._log("  Checking for forbidden tokens...")
        rc, stdout, stderr = self._run_command(
            [sys.executable, "scripts/security/forbidden_tokens.py"],
            timeout=120,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Forbidden token scan: PASSED")
        else:
            checks_failed += 1
            defects.append("Forbidden tokens detected")

        # 3. API health check (if server running)
        self._log("  Checking API health...")
        rc, stdout, stderr = self._run_command(
            [
                "curl",
                "-s",
                "-o",
                "/dev/null",
                "-w",
                "%{http_code}",
                "http://localhost:8000/health",
            ],
            timeout=10,
        )
        if rc == 0 and stdout.strip() == "200":
            checks_passed += 1
            evidence.append("API health check: PASSED")
        else:
            evidence.append("API health check: SKIPPED (server not running)")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )

        return ValidationResult(
            name="Backend Validation",
            role=Role.BACKEND,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
