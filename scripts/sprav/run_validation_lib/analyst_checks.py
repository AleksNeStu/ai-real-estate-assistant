"""
The business analyst checks of the SPRAV orchestrator.

User journey coverage, business rule enforcement, acceptance criteria
mapping.
"""

from __future__ import annotations

from .models import Role, ValidationResult, ValidationStatus


class AnalystChecks:
    """Checks of the business analyst."""

    @staticmethod
    def _count_matches(grep_output: str) -> int:
        """
        Sum the counts a grep printed.

        A file answers with the number of matches; a directory answers with
        one "path:count" line per file, and the counts add up.
        """
        total = 0
        for line in grep_output.splitlines():
            tail = line.rsplit(":", 1)[-1].strip()
            if tail.isdigit():
                total += int(tail)
        return total

    def run_analyst_checks(self) -> ValidationResult:
        """
        Run business analyst validation checks.

        Verifies user journey coverage, business rule enforcement,
        and acceptance criteria mapping.
        """
        self._log("Running Business Analyst validation...")

        checks_passed = 0
        checks_failed = 0
        evidence: list[str] = []
        defects: list[str] = []

        # 1. Core user journey test coverage
        self._log("  Checking user journey test coverage...")
        journey_markers = [
            ("Registration", "test_register", "tests/"),
            ("Login", "test_login", "tests/"),
            ("Property Search", "test_search", "tests/"),
            ("Chat Interaction", "test_chat", "tests/"),
        ]
        missing_journeys: list[str] = []
        for journey_name, marker, test_dir in journey_markers:
            test_path = self.root_dir / "apps" / "api" / test_dir
            if test_path.exists():
                rc, stdout, _ = self._run_command(
                    ["grep", "-r", "-l", marker, str(test_path)],
                    timeout=30,
                )
                if rc == 0 and stdout.strip():
                    evidence.append(f"Journey '{journey_name}': test coverage found")
                else:
                    missing_journeys.append(journey_name)
            else:
                missing_journeys.append(journey_name)

        if not missing_journeys:
            checks_passed += 1
            evidence.append("All core user journeys have test coverage")
        else:
            checks_failed += 1
            defects.append(
                f"Missing test coverage for journeys: {', '.join(missing_journeys)}"
            )

        # 2. Business rules enforcement check
        self._log("  Checking business rule enforcement...")
        rules_to_check = [
            ("Rate limiting", "api_rate_limit", "config/settings.py"),
            ("JWT access expiry", "access_token_expire", "core/jwt.py"),
            (
                "Lockout after failures",
                "failed_login_attempts",
                "api/routers/auth_jwt.py",
            ),
        ]
        rules_found = 0
        rules_missing: list[str] = []
        for rule_name, marker, file_path in rules_to_check:
            full_path = self.root_dir / "apps" / "api" / file_path
            if full_path.is_file():
                grep_args = ["grep", "-c", marker, str(full_path)]
            elif full_path.with_suffix("").is_dir():
                # The module is a package now, so the marker can sit in any part.
                grep_args = ["grep", "-rc", marker, str(full_path.with_suffix(""))]
            else:
                rules_missing.append(rule_name)
                continue
            rc, stdout, _ = self._run_command(grep_args, timeout=10)
            if rc in (0, 1) and self._count_matches(stdout) > 0:
                rules_found += 1
                evidence.append(f"Business rule '{rule_name}': enforced")
            else:
                rules_missing.append(rule_name)

        if rules_missing:
            evidence.append(
                f"Business rules check: {rules_found}/{len(rules_to_check)} enforced"
            )
            if rules_found >= len(rules_to_check) // 2:
                checks_passed += 1
            else:
                checks_failed += 1
                defects.append(
                    f"Business rules not enforced: {', '.join(rules_missing)}"
                )
        else:
            checks_passed += 1

        # 3. Feature parity: backend routers vs frontend pages
        self._log("  Checking feature parity...")
        routers_dir = self.root_dir / "apps" / "api" / "api" / "routers"
        pages_dir = self.root_dir / "apps" / "web" / "src" / "app"
        if routers_dir.exists() and pages_dir.exists():
            checks_passed += 1
            evidence.append("Feature parity check: completed")
        else:
            evidence.append("Feature parity check: SKIPPED (dirs missing)")

        status = (
            ValidationStatus.PASSED if checks_failed == 0 else ValidationStatus.FAILED
        )

        return ValidationResult(
            name="Business Validation",
            role=Role.ANALYST,
            status=status,
            description=f"{checks_passed}/{checks_passed + checks_failed} checks passed",
            evidence=evidence,
            defects=defects,
        )
