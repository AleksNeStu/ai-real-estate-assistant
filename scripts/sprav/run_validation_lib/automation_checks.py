"""
The automation checks of the SPRAV orchestrator.

CI pipeline, security scans, Docker builds.
"""

from __future__ import annotations

import json
import sys

from .models import Role, ValidationResult, ValidationStatus


class AutomationChecks:
    """Checks of the automation engineer."""

    def run_automation_checks(self, quick: bool = False) -> ValidationResult:
        """
        Run automation engineer validation checks.

        Validates CI pipeline, security scans, Docker builds.
        """
        self._log("Running Automation Engineer validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Run security scans
        self._log("  Running security scans...")
        rc, stdout, stderr = self._run_command(
            [
                sys.executable,
                "scripts/security/local_scan.py",
                "--quick" if quick else "",
            ],
            timeout=300,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Security scans: PASSED")
        else:
            checks_failed += 1
            defects.append(
                f"Security scan failed: {stderr[:200] if stderr else stdout[:200]}"
            )

        # 2. Run backend tests
        self._log("  Running backend tests...")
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
            checks_passed += 1
            evidence.append("Backend unit tests: PASSED")
        else:
            checks_failed += 1
            defects.append("Backend unit tests failed")

        # 3. Run frontend tests
        self._log("  Running frontend tests...")
        rc, stdout, stderr = self._run_command(
            ["npm", "run", "test:ci"],
            cwd=self.root_dir / "apps" / "web",
            timeout=600,
        )
        if rc == 0:
            checks_passed += 1
            evidence.append("Frontend tests: PASSED")
        else:
            checks_failed += 1
            defects.append("Frontend tests failed")

        # 4. npm audit
        self._log("  Running npm audit...")
        rc, stdout, stderr = self._run_command(
            ["npm", "audit", "--production", "--json"],
            cwd=self.root_dir / "apps" / "web",
            timeout=60,
        )
        try:
            audit_data = json.loads(stdout) if stdout.strip() else {}
            vulns = audit_data.get("metadata", {}).get("vulnerabilities", {})
            critical = vulns.get("critical", 0)
            high = vulns.get("high", 0)
            total = sum(vulns.values()) if isinstance(vulns, dict) else 0
            if critical == 0 and high == 0:
                checks_passed += 1
                evidence.append(
                    f"npm audit: PASSED ({total} low/medium vulnerabilities)"
                )
            else:
                checks_failed += 1
                defects.append(
                    f"npm audit: {critical} critical, {high} high vulnerabilities"
                )
        except (json.JSONDecodeError, AttributeError):
            # If audit can't parse, treat as warning
            if rc == 0:
                checks_passed += 1
                evidence.append("npm audit: PASSED")
            else:
                evidence.append("npm audit: SKIPPED (parse error)")

        # 5. Docker build (if not quick mode)
        if not quick:
            self._log("  Building Docker images...")
            rc, stdout, stderr = self._run_command(
                [
                    "docker",
                    "compose",
                    "-f",
                    "deploy/compose/docker-compose.yml",
                    "build",
                ],
                timeout=600,
            )
            if rc == 0:
                checks_passed += 1
                evidence.append("Docker build: PASSED")
            else:
                checks_failed += 1
                defects.append("Docker build failed")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )
        if defects and any("critical" in d.lower() for d in defects):
            status = ValidationStatus.BLOCKER

        return ValidationResult(
            name="Automation Pipeline",
            role=Role.AUTOMATION,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
