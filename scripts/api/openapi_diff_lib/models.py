"""The difference between the baseline and the current schema."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Change:
    """One difference between the baseline and the current schema."""

    severity: str
    kind: str
    context: str
    endpoint: str
    field_path: str
    message: str
    impact: str
    status: str = ""
    endpoints: list[str] = field(default_factory=list)

    @property
    def location(self) -> str:
        where = self.endpoint
        if self.status:
            where = f"{where} ({self.status})"
        if self.field_path:
            where = f"{where} -> {self.field_path}"
        return where

    def render(self) -> str:
        lines = [f"  [{self.severity.upper()}] {self.location}", f"    {self.message}"]
        if self.endpoints:
            lines.append(f"    used by: {', '.join(self.endpoints)}")
        lines.append(f"    consumer impact: {self.impact}")
        return "\n".join(lines)

    def annotation(self) -> str:
        """The change as a GitHub Actions error annotation."""
        title = self.location.replace("%", "%25").replace("\n", " ")
        body = self.message
        if self.endpoints:
            body += f" (used by: {', '.join(self.endpoints)})"
        body += f" - consumer impact: {self.impact}"
        return f"::error title=Breaking API change: {title}::{body}"
