"""
The SPRAV orchestrator.

It coordinates the validation activities across the SPRAV agent roles: it
runs the checks, aggregates the results, and builds the report.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .analyst_checks import AnalystChecks
from .architecture_checks import ArchitectChecks
from .automation_checks import AutomationChecks
from .backend_checks import BackendChecks
from .frontend_checks import FrontendChecks
from .integrity_checks import IntegrityChecks
from .models import Role, SPRAVReport, ValidationResult, ValidationStatus
from .qa_checks import QAChecks


class SPRAVOrchestrator(
    AutomationChecks,
    ArchitectChecks,
    QAChecks,
    BackendChecks,
    FrontendChecks,
    AnalystChecks,
    IntegrityChecks,
):
    """
    Main SPRAV validation orchestrator.

    Coordinates validation activities across all agent roles.
    """

    def __init__(
        self,
        root_dir: Path,
        release_version: str = "unknown",
        verbose: bool = False,
    ):
        """
        Initialize the SPRAV orchestrator.

        Args:
            root_dir: Root directory of the project
            release_version: Version being validated
            verbose: Enable verbose output
        """
        self.root_dir = Path(root_dir).resolve()
        self.release_version = release_version
        self.verbose = verbose
        self.results: list[ValidationResult] = []
        self.start_time: datetime | None = None

    def _log(self, message: str, level: str = "INFO") -> None:
        """Log message with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = f"[{timestamp}] [{level}]"
        if level == "ERROR":
            print(f"\033[91m{prefix} {message}\033[0m", file=sys.stderr)
        elif level == "WARNING":
            print(f"\033[93m{prefix} {message}\033[0m")
        elif level == "SUCCESS":
            print(f"\033[92m{prefix} {message}\033[0m")
        elif self.verbose or level == "INFO":
            print(f"{prefix} {message}")

    def _run_command(
        self,
        cmd: list[str],
        cwd: Path | None = None,
        timeout: int = 600,
    ) -> tuple[int, str, str]:
        """
        Run a command and return exit code, stdout, stderr.

        Args:
            cmd: Command to run
            cwd: Working directory
            timeout: Timeout in seconds

        Returns:
            Tuple of (exit_code, stdout, stderr)
        """
        if cwd is None:
            cwd = self.root_dir

        try:
            result = subprocess.run(
                self._resolve_command(cmd),
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return 124, "", f"Command timed out after {timeout}s"
        except Exception as e:
            return 1, "", str(e)

    @staticmethod
    def _resolve_command(cmd: list[str]) -> list[str]:
        """
        Make the command runnable on this platform.

        npm and npx are .cmd shims on Windows, and a subprocess cannot run
        them by name: without this the frontend checks of the sweep report a
        failure that never happened.
        """
        if os.name != "nt" or not cmd:
            return cmd
        executable = shutil.which(cmd[0])
        if not executable or not executable.lower().endswith((".cmd", ".bat")):
            return cmd
        comspec = os.environ.get("COMSPEC", "cmd.exe")
        return [comspec, "/c", executable, *cmd[1:]]

    def run_all_validations(
        self,
        roles: list[Role] | None = None,
        quick: bool = False,
    ) -> SPRAVReport:
        """
        Run all validation checks.

        Args:
            roles: Specific roles to run (None = all)
            quick: Skip slower checks

        Returns:
            Complete SPRAV report
        """
        self.start_time = datetime.now()
        self._log(f"Starting SPRAV validation for release {self.release_version}")
        self._log("=" * 60)

        if roles is None:
            roles = list(Role)

        # Run validations by role
        if Role.AUTOMATION in roles:
            self.results.append(self.run_automation_checks(quick))

        if Role.ARCHITECT in roles:
            self.results.append(self.run_architect_checks())

        if Role.QA in roles:
            self.results.append(self.run_qa_checks(quick))

        if Role.BACKEND in roles:
            self.results.append(self.run_backend_checks())

        if Role.FRONTEND in roles:
            self.results.append(self.run_frontend_checks())

        if Role.ANALYST in roles:
            self.results.append(self.run_analyst_checks())

        # Cross-cutting checks (run as separate results)
        if not quick:
            integrity_ok, integrity_ev, integrity_def = self.check_data_integrity()
            self.results.append(
                ValidationResult(
                    name="Data Integrity",
                    role=Role.TEAM_LEAD,
                    status=(
                        ValidationStatus.PASSED
                        if integrity_ok
                        else ValidationStatus.FAILED
                    ),
                    description="Data store integrity validation",
                    evidence=integrity_ev,
                    defects=integrity_def,
                )
            )

            rollback_ok, rollback_ev, rollback_def = self.check_rollback_readiness()
            self.results.append(
                ValidationResult(
                    name="Rollback Readiness",
                    role=Role.TEAM_LEAD,
                    status=(
                        ValidationStatus.PASSED
                        if rollback_ok
                        else ValidationStatus.WARNING
                    ),
                    description="Rollback procedure validation",
                    evidence=rollback_ev,
                    defects=rollback_def,
                )
            )

        # Determine overall status
        if any(r.status == ValidationStatus.BLOCKER for r in self.results):
            overall_status = ValidationStatus.BLOCKER
        elif any(r.status == ValidationStatus.FAILED for r in self.results):
            overall_status = ValidationStatus.FAILED
        elif any(r.status == ValidationStatus.WARNING for r in self.results):
            overall_status = ValidationStatus.WARNING
        else:
            overall_status = ValidationStatus.PASSED

        # Generate recommendation
        if overall_status == ValidationStatus.PASSED:
            recommendation = "GO - All validations passed. Release is ready."
        elif overall_status == ValidationStatus.WARNING:
            recommendation = "CONDITIONAL GO - Warnings present but not blocking. Review before release."
        elif overall_status == ValidationStatus.FAILED:
            recommendation = (
                "NO-GO - Some validations failed. Fix issues before release."
            )
        else:
            recommendation = "NO-GO - Critical blockers found. Release blocked."

        self._log("=" * 60)
        self._log(
            f"Validation complete: {overall_status.value}",
            "SUCCESS" if overall_status == ValidationStatus.PASSED else "ERROR",
        )

        return SPRAVReport(
            release_version=self.release_version,
            timestamp=self.start_time.isoformat(),
            overall_status=overall_status,
            results=self.results,
            go_criteria=self._get_go_criteria(),
            no_go_criteria=self._get_no_go_criteria(),
            recommendation=recommendation,
        )

    def _get_go_criteria(self) -> list[str]:
        """Get GO criteria checklist."""
        return [
            "All automated tests pass (`make ci` succeeds)",
            "No Critical or High severity defects open",
            "Coverage gates met (90% unit, 70% integration)",
            "Security scans pass (0 secrets, 0 high-confidence issues)",
            "Docker deployment succeeds with health checks",
            "Core user journeys validated",
        ]

    def _get_no_go_criteria(self) -> list[str]:
        """Get NO-GO criteria checklist."""
        return [
            "Any Critical defect unresolved",
            "Security vulnerability with known exploit",
            "Coverage below thresholds",
            "Docker deployment fails",
            "Core functionality broken",
        ]
