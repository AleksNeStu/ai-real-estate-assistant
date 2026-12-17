"""
The data model of the SPRAV validation report.

The statuses, the roles and the report itself - the shapes every check
returns and every report is written from.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ValidationStatus(str, Enum):
    """Validation result status."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    WARNING = "WARNING"
    BLOCKER = "BLOCKER"


class Role(str, Enum):
    """SPRAV agent roles."""

    TEAM_LEAD = "team-lead"
    ARCHITECT = "architect"
    QA = "qa"
    ANALYST = "analyst"
    AUTOMATION = "automation"
    FRONTEND = "frontend"
    BACKEND = "backend"


@dataclass
class ValidationResult:
    """Result of a validation check."""

    name: str
    role: Role
    status: ValidationStatus
    description: str
    details: str | None = None
    evidence: list[str] = field(default_factory=list)
    defects: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0


@dataclass
class SPRAVReport:
    """Complete SPRAV validation report."""

    release_version: str
    timestamp: str
    overall_status: ValidationStatus
    results: list[ValidationResult]
    go_criteria: list[str]
    no_go_criteria: list[str]
    recommendation: str

    @property
    def passed_count(self) -> int:
        return sum(1 for r in self.results if r.status == ValidationStatus.PASSED)

    @property
    def failed_count(self) -> int:
        return sum(1 for r in self.results if r.status == ValidationStatus.FAILED)

    @property
    def blocker_count(self) -> int:
        return sum(1 for r in self.results if r.status == ValidationStatus.BLOCKER)

    @property
    def warning_count(self) -> int:
        return sum(1 for r in self.results if r.status == ValidationStatus.WARNING)

    @property
    def skipped_count(self) -> int:
        return sum(1 for r in self.results if r.status == ValidationStatus.SKIPPED)
