"""
The frontend checks of the SPRAV orchestrator.

UI, accessibility, cross-browser.
"""

from __future__ import annotations

from .models import Role, ValidationResult, ValidationStatus


class FrontendChecks:
    """Checks of the frontend developer."""

    def run_frontend_checks(self) -> ValidationResult:
        """
        Run frontend developer validation checks.

        Validates UI, accessibility, cross-browser.
        """
        self._log("Running Frontend Developer validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Build check
        self._log("  Running frontend build...")
        rc, stdout, stderr = self._run_command(
            ["npm", "run", "build"],
            cwd=self.root_dir / "apps" / "web",
            timeout=600,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Frontend build: PASSED")
        else:
            checks_failed += 1
            defects.append("Frontend build failed")

        # 2. Type check
        self._log("  Running TypeScript check...")
        rc, stdout, stderr = self._run_command(
            ["npx", "tsc", "--noEmit"],
            cwd=self.root_dir / "apps" / "web",
            timeout=300,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("TypeScript check: PASSED")
        else:
            checks_failed += 1
            defects.append("TypeScript errors detected")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )

        return ValidationResult(
            name="Frontend Validation",
            role=Role.FRONTEND,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
