"""The log of the connectors ends after the days the documentation names."""

import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from notifications.scheduler import NotificationScheduler

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


@pytest.fixture
def logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("MCP_AUDIT_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("MCP_AUDIT_RETENTION_DAYS", "30")
    for days in (1, 29, 31, 90):
        day = datetime.now(UTC) - timedelta(days=days)
        file = tmp_path / f"mcp_audit_{day:%Y-%m-%d}.csv"
        file.write_text("time\n", encoding="utf-8")
        then = time.time() - days * 86_400
        os.utime(file, (then, then))
    return tmp_path


def test_old_files_go_once_a_day(logs: Path) -> None:
    """The cleanup was written and documented, and nothing ever called it."""
    scheduler = NotificationScheduler(MagicMock(), can_deliver=False)

    assert scheduler._run_connector_log_cleanup(NOW) == {"removed": 2}
    assert len(list(logs.iterdir())) == 2
    assert scheduler._run_connector_log_cleanup(NOW + timedelta(hours=1))["removed"] == 0
    assert scheduler._run_connector_log_cleanup(NOW + timedelta(days=1)) == {"removed": 0}


def test_the_scheduler_runs_it(logs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = NotificationScheduler(MagicMock(), can_deliver=False)
    for job in ("_run_price_snapshot_capture", "_run_anomaly_detection"):
        monkeypatch.setattr(scheduler, job, lambda now: {})
    for job in ("_run_buyer_memory_purge", "_run_chat_purge"):
        monkeypatch.setattr(scheduler, job, lambda now: {})

    assert scheduler.run_pending(NOW)["stats"]["connector_logs_removed"] == 2
