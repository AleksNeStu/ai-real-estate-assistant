"""The background thread: its jobs, their results, and that one failure stops nothing."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

import extensions
from data.schemas import Property, PropertyCollection
from db import database
from db.models import Base, SavedSearchDB, User
from notifications.scheduler import NotificationScheduler

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_email_service():
    return MagicMock()


@pytest.fixture
def scheduler(mock_email_service):
    return NotificationScheduler(
        email_service=mock_email_service, storage_path_alerts=".test_alerts"
    )


def _make_property(**overrides):
    defaults = dict(id="prop-1", price=1000, city="CityA", rooms=2, bathrooms=1)
    defaults.update(overrides)
    return Property(**defaults)


# ===========================================================================
# 1. Thread lifecycle
# ===========================================================================


class TestStartStop:
    def test_start_creates_thread(self, scheduler):
        scheduler.start()
        try:
            assert scheduler._thread is not None
            assert scheduler._thread.is_alive()
            assert scheduler._thread.daemon is True
            assert scheduler._thread.name == "NotificationScheduler"
        finally:
            scheduler.stop()

    def test_start_idempotent(self, scheduler):
        """Second call to start() while thread alive returns immediately."""
        scheduler.start()
        first_thread = scheduler._thread
        scheduler.start()  # should hit the early-return at line 80
        assert scheduler._thread is first_thread
        scheduler.stop()

    def test_stop_without_start(self, scheduler):
        """stop() is safe even if start() was never called."""
        scheduler.stop()  # should not raise


# ===========================================================================
# 2. run_pending orchestration
# ===========================================================================


class TestRunPending:
    NOW = datetime(2023, 6, 15, 9, 0, 0)

    def test_every_job_reports_its_result(self, scheduler):
        with (
            patch.object(scheduler, "_run_search_alerts", return_value={"letters": 3, "failed": 1}),
            patch.object(scheduler, "_run_price_snapshot_capture", return_value={"captured": 5}),
            patch.object(scheduler, "_run_anomaly_detection", return_value={"alerts_sent": 2}),
            patch.object(scheduler, "_run_buyer_memory_purge", return_value={"purged": 7}),
            patch.object(scheduler, "_run_chat_purge", return_value={"purged": 4}),
            patch.object(scheduler, "_run_connector_log_cleanup", return_value={"removed": 6}),
        ):
            result = scheduler.run_pending(now=self.NOW)

        assert result == {
            "stats": {
                "search_alert_letters": 3,
                "search_alerts_failed": 1,
                "price_snapshots": 5,
                "anomaly_alerts": 2,
                "buyer_memory_purged": 7,
                "chats_purged": 4,
                "connector_logs_removed": 6,
            },
            "errors": [],
        }

    def test_an_error_is_reported_and_does_not_end_the_thread(self, scheduler):
        with patch.object(scheduler, "_run_search_alerts", side_effect=RuntimeError("boom")):
            result = scheduler.run_pending(now=self.NOW)

        assert result["errors"] == ["boom"]


class TestExtensionJobs:
    """What a distribution adds runs after the jobs of the application."""

    NOW = datetime(2026, 12, 22, 10, 0)

    @pytest.fixture(autouse=True)
    def own_jobs(self, scheduler):
        with (
            patch.object(scheduler, "_run_search_alerts", return_value={}) as first,
            patch.object(scheduler, "_run_price_snapshot_capture", return_value={}),
            patch.object(scheduler, "_run_anomaly_detection", return_value={}),
            patch.object(scheduler, "_run_buyer_memory_purge", return_value={}),
        ):
            yield first

    @pytest.fixture
    def install(self, monkeypatch):
        def _install(**jobs):
            found = []
            for name, own in jobs.items():
                module = ModuleType(name)
                module.jobs = own
                found.append(extensions.Extension(name, module, ()))
            monkeypatch.setattr(extensions, "load", lambda: tuple(found))

        return _install

    @staticmethod
    def _job(runs, label, *, name="sync", every_seconds=600, error=None):
        async def run():
            runs.append(label)
            if error:
                raise error

        return extensions.Job(name=name, every_seconds=every_seconds, run=run)

    def _rounds(self, scheduler, *seconds):
        for second in seconds:
            scheduler.run_pending(now=self.NOW + timedelta(seconds=second))

    def test_a_job_runs_when_its_interval_has_passed(self, scheduler, install):
        runs = []
        install(plus=[self._job(runs, "sync")])

        self._rounds(scheduler, 0, 599)
        assert runs == ["sync"]

        self._rounds(scheduler, 600, 1199)
        assert runs == ["sync", "sync"]

    def test_two_jobs_of_one_name_have_a_timer_each(self, scheduler, install):
        runs = []
        install(
            plus=[self._job(runs, "plus")],
            other=[self._job(runs, "other", every_seconds=60)],
        )

        self._rounds(scheduler, 0, 60)

        assert runs == ["plus", "other", "other"]

    @pytest.mark.parametrize("error", [RuntimeError("one\ntwo"), asyncio.CancelledError()])
    def test_a_job_that_fails_waits_its_interval_and_stops_no_other(
        self, scheduler, install, caplog, error
    ):
        runs = []
        install(plus=[self._job(runs, "fails", error=error), self._job(runs, "works", name="b")])

        self._rounds(scheduler, 0, 60)
        assert runs == ["fails", "works"]
        (record,) = caplog.records
        assert "plus" in record.getMessage() and "sync" in record.getMessage()
        assert "\n" not in record.getMessage()

        self._rounds(scheduler, 600)
        assert runs == ["fails", "works"] * 2

    def test_an_error_of_the_application_does_not_keep_them_from_running(
        self, scheduler, install, own_jobs
    ):
        runs = []
        install(plus=[self._job(runs, "sync")])
        own_jobs.side_effect = RuntimeError("boom")

        result = scheduler.run_pending(now=self.NOW)

        assert runs == ["sync"]
        assert result["errors"] == ["boom"]

    def test_an_extension_without_jobs_is_fine(self, scheduler, monkeypatch):
        plus = extensions.Extension("plus", ModuleType("plus"), ())
        monkeypatch.setattr(extensions, "load", lambda: (plus,))

        assert scheduler.run_pending(now=self.NOW)["errors"] == []


class TestSearchAlerts:
    """The scheduler against a real database file, as the application runs it."""

    NOW = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)

    @pytest.fixture
    def saved_search(self, tmp_path, monkeypatch):
        url = f"sqlite+aiosqlite:///{tmp_path}/auth.db"
        monkeypatch.setattr(database, "get_database_url", lambda: url)

        async def _prepare():
            engine = database.create_engine(url)
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            async with async_sessionmaker(engine)() as session:
                session.add(User(id="anna", email="anna@example.com"))
                await session.flush()
                session.add(
                    SavedSearchDB(
                        user_id="anna",
                        name="Kraków",
                        filters={"city": "Kraków"},
                        alert_frequency="instant",
                    )
                )
                await session.commit()
            await engine.dispose()

        asyncio.run(_prepare())

    @staticmethod
    def _catalogue(*ids):
        listings = [_make_property(id=id, city="Kraków") for id in ids]
        return PropertyCollection(properties=listings, total_count=len(listings))

    def _rounds(self, scheduler, *catalogues):
        for catalogue in catalogues:
            with patch("notifications.scheduler.load_collection", return_value=catalogue):
                scheduler._run_search_alerts(self.NOW)

    def test_a_new_listing_reaches_the_owner_of_the_search(
        self, saved_search, scheduler, mock_email_service
    ):
        self._rounds(scheduler, self._catalogue("a"), self._catalogue("a", "b"))

        (call,) = mock_email_service.send_email.call_args_list
        assert call.kwargs["to_email"] == "anna@example.com"
        assert "/en/property/b" in call.kwargs["body"]

    def test_nothing_is_marked_as_told_without_a_mail_server(
        self, saved_search, scheduler, mock_email_service
    ):
        silent = NotificationScheduler(email_service=MagicMock(), can_deliver=False)
        self._rounds(scheduler, self._catalogue("a"))
        self._rounds(silent, self._catalogue("a", "b"))
        assert silent._email_service.send_email.call_count == 0

        self._rounds(scheduler, self._catalogue("a", "b"))

        assert mock_email_service.send_email.call_count == 1


# ===========================================================================
# Price snapshots
# ===========================================================================


class TestPriceSnapshotCapture:
    def test_interval_not_elapsed(self, scheduler):
        """Snapshot skipped if interval hasn't elapsed (lines 481-483)."""
        scheduler._last_price_snapshot = datetime(2023, 1, 1, 12, 0, 0)
        now = datetime(2023, 1, 1, 12, 30, 0)  # 30 min < 1 hour
        stats = scheduler._run_price_snapshot_capture(now)
        assert stats["captured"] == 0
        assert stats.get("reason") == "interval_not_elapsed"

    def test_interval_elapsed_runs_capture(self, scheduler):
        """Snapshot runs after interval elapsed."""
        scheduler._last_price_snapshot = datetime(2023, 1, 1, 10, 0, 0)
        now = datetime(2023, 1, 1, 12, 0, 0)  # 2 hours > 1 hour

        with patch(
            "notifications.scheduler.NotificationScheduler._capture_price_snapshots_async",
            new_callable=AsyncMock,
            return_value={"captured": 5, "skipped": 1},
        ):
            stats = scheduler._run_price_snapshot_capture(now)

        assert stats["captured"] == 5
        assert scheduler._last_price_snapshot == now

    def test_first_run_no_last_snapshot(self, scheduler):
        """First run (no _last_price_snapshot) should execute (line 480 None)."""
        scheduler._last_price_snapshot = None
        now = datetime(2023, 1, 1, 12, 0, 0)

        with patch(
            "notifications.scheduler.NotificationScheduler._capture_price_snapshots_async",
            new_callable=AsyncMock,
            return_value={"captured": 3},
        ):
            stats = scheduler._run_price_snapshot_capture(now)

        assert stats["captured"] == 3

    def test_capture_exception_returns_error(self, scheduler):
        """Exception during capture returns error dict (lines 495-497)."""
        scheduler._last_price_snapshot = None
        now = datetime(2023, 1, 1, 12, 0, 0)

        with patch(
            "notifications.scheduler.NotificationScheduler._capture_price_snapshots_async",
            new_callable=AsyncMock,
            side_effect=RuntimeError("db fail"),
        ):
            stats = scheduler._run_price_snapshot_capture(now)

        assert stats["captured"] == 0
        assert "db fail" in stats["error"]

    @pytest.mark.asyncio
    async def test_async_capture_success(self, scheduler):
        with patch("services.price_snapshot_service.get_price_snapshot_service") as mock_get:
            mock_service = MagicMock()
            mock_service.capture_all_property_prices = AsyncMock(
                return_value={"captured": 10, "skipped": 2}
            )
            mock_get.return_value = mock_service

            now = datetime(2023, 1, 1, 12, 0, 0)
            stats = await scheduler._capture_price_snapshots_async(now)

        assert stats["captured"] == 10

    @pytest.mark.asyncio
    async def test_async_capture_exception(self, scheduler):
        """Exception in async capture returns error (lines 521-523)."""
        with patch(
            "services.price_snapshot_service.get_price_snapshot_service",
            side_effect=RuntimeError("service init failed"),
        ):
            now = datetime(2023, 1, 1, 12, 0, 0)
            stats = await scheduler._capture_price_snapshots_async(now)

        assert stats["captured"] == 0
        assert "service init failed" in stats["error"]


# ===========================================================================
# 10. Anomaly Detection
# ===========================================================================


class TestAnomalyDetection:
    def test_interval_not_elapsed(self, scheduler):
        scheduler._last_anomaly_check = datetime(2023, 1, 1, 12, 0, 0)
        now = datetime(2023, 1, 1, 12, 30, 0)
        stats = scheduler._run_anomaly_detection(now)
        assert stats["alerts_sent"] == 0
        assert stats.get("reason") == "interval_not_elapsed"

    def test_interval_elapsed_runs_detection(self, scheduler):
        scheduler._last_anomaly_check = datetime(2023, 1, 1, 10, 0, 0)
        now = datetime(2023, 1, 1, 12, 0, 0)

        with patch(
            "notifications.scheduler.NotificationScheduler._run_anomaly_detection_async",
            new_callable=AsyncMock,
            return_value={"alerts_sent": 2, "total_anomalies": 3},
        ):
            stats = scheduler._run_anomaly_detection(now)

        assert stats["alerts_sent"] == 2
        assert scheduler._last_anomaly_check == now

    def test_first_run_no_last_check(self, scheduler):
        scheduler._last_anomaly_check = None
        now = datetime(2023, 1, 1, 12, 0, 0)

        with patch(
            "notifications.scheduler.NotificationScheduler._run_anomaly_detection_async",
            new_callable=AsyncMock,
            return_value={"alerts_sent": 1},
        ):
            stats = scheduler._run_anomaly_detection(now)

        assert stats["alerts_sent"] == 1

    def test_detection_exception_returns_error(self, scheduler):
        scheduler._last_anomaly_check = None
        now = datetime(2023, 1, 1, 12, 0, 0)

        with patch(
            "notifications.scheduler.NotificationScheduler._run_anomaly_detection_async",
            new_callable=AsyncMock,
            side_effect=RuntimeError("oops"),
        ):
            stats = scheduler._run_anomaly_detection(now)

        assert stats["alerts_sent"] == 0
        assert "oops" in stats["error"]

    @pytest.mark.asyncio
    async def test_async_detection_full_flow(self, scheduler):
        """Full async detection flow with mocked DB (lines 580-603)."""
        mock_session = AsyncMock()

        # Build a mock async context manager for get_db_context()
        @asynccontextmanager
        async def mock_get_db_context():
            yield mock_session

        mock_anomaly_repo = MagicMock()
        mock_price_repo = MagicMock()
        mock_stats = {"total_anomalies": 2, "alerts_sent": 1}
        mock_service_instance = MagicMock()
        mock_service_instance.run_daily_analysis = AsyncMock(return_value=mock_stats)

        with (
            patch("db.database.get_db_context", mock_get_db_context),
            patch("db.repositories.AnomalyRepository", return_value=mock_anomaly_repo),
            patch("db.repositories.PriceSnapshotRepository", return_value=mock_price_repo),
            patch("notifications.scheduler.AnomalyService", return_value=mock_service_instance),
        ):
            now = datetime(2023, 1, 1, 12, 0, 0)
            stats = await scheduler._run_anomaly_detection_async(now)

        assert stats["total_anomalies"] == 2
        assert stats["alerts_sent"] == 1


# ===========================================================================
# 11. Search sync methods (add_or_update_search, remove_search, get_search, get_all_searches)
# ===========================================================================


# ===========================================================================
# 12. _run_loop integration
# ===========================================================================


class TestRunLoop:
    def test_run_loop_stops_on_event(self, scheduler):
        """_run_loop calls run_pending and exits when stop_event is set."""
        scheduler._poll_interval_seconds = 0  # no wait
        call_count = 0

        def counting_run_pending(now=None):
            nonlocal call_count
            call_count += 1
            if call_count >= 2:
                scheduler._stop_event.set()  # break loop
            return {"stats": {}, "errors": []}

        scheduler.run_pending = counting_run_pending
        scheduler._run_loop()
        assert call_count >= 2


# ===========================================================================
# 13. Edge cases and defaults
# ===========================================================================


class TestEdgeCases:
    def test_poll_interval_default(self, mock_email_service):
        s = NotificationScheduler(email_service=mock_email_service)
        assert s._poll_interval_seconds == 60

    def test_anomaly_service_none_by_default(self, mock_email_service):
        s = NotificationScheduler(email_service=mock_email_service)
        assert s._anomaly_service is None
