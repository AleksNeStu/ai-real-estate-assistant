"""
The background work of the application, on one thread.

Handles:
- alerts for saved searches (`services/search_alerts.py`)
- hourly price snapshots and anomaly detection
- the retention of the buyer's memory, of the conversations with the assistant and of
  the log of the connectors
- the jobs of the extensions (`extensions.py`)
"""

import asyncio
import logging
import threading
from datetime import UTC, datetime
from typing import Any, Dict, List, Optional

import extensions
from config.state import state_path
from core.security_utils import sanitize_for_log
from notifications.alert_manager import AlertManager
from notifications.email_service import EmailService
from services.anomaly_service import AnomalyService
from utils.property_cache import load_collection

logger = logging.getLogger(__name__)


class NotificationScheduler:
    """Runs the periodic jobs, one after another."""

    def __init__(
        self,
        email_service: EmailService,
        poll_interval_seconds: int = 60,
        storage_path_alerts: Optional[str] = None,
        can_deliver: bool = True,
    ):
        """
        Args:
            email_service: The mail transport
            poll_interval_seconds: The pause between two rounds
            storage_path_alerts: Where the operator's alerts are kept (default: .alerts)
            can_deliver: False when the transport only pretends to send. A
                search alert is then not marked as told, because it was not.
        """
        self._email_service = email_service
        self._poll_interval_seconds = poll_interval_seconds
        self._storage_path_alerts = storage_path_alerts or str(state_path(".alerts"))
        self._can_deliver = can_deliver

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # Price snapshot tracking (Price History & Trends)
        self._price_snapshot_interval_seconds: int = 3600  # 1 hour default
        self._last_price_snapshot: Optional[datetime] = None

        # Anomaly detection tracking (Market Anomaly Detection)
        self._anomaly_service: Optional[AnomalyService] = None
        self._anomaly_check_interval_seconds: float = 3600.0  # 1 hour default
        self._last_anomaly_check: Optional[datetime] = None

        # Buyer memory retention (the buyer's memory expires)
        self._buyer_memory_purge_interval_seconds: int = 3600  # 1 hour default
        self._last_buyer_memory_purge: Optional[datetime] = None

        # Conversations with the assistant (they expire too)
        self._chat_purge_interval_seconds: int = 3600  # 1 hour default
        self._last_chat_purge: Optional[datetime] = None

        # The log of the connectors
        self._connector_log_interval_seconds: int = 86_400  # its files are of a day each
        self._last_connector_log_cleanup: Optional[datetime] = None

        # When a job of an extension last started, by package and name
        self._last_extension_jobs: Dict[tuple[str, str], datetime] = {}

    def start(self) -> None:
        """Start the scheduler thread."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, daemon=True, name="NotificationScheduler"
        )
        self._thread.start()
        logger.info("Notification scheduler started")

    def stop(self, timeout_seconds: float = 2.0) -> None:
        """Stop the scheduler thread."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=timeout_seconds)
        logger.info("Notification scheduler stopped")

    def run_pending(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Run pending tasks (digests, instant alerts).

        Args:
            now: Current time override (for testing)

        Returns:
            Stats dictionary
        """
        check_time = now or datetime.now()
        stats = {
            "search_alert_letters": 0,
            "search_alerts_failed": 0,
            "price_snapshots": 0,
            "anomaly_alerts": 0,
            "buyer_memory_purged": 0,
            "chats_purged": 0,
            "connector_logs_removed": 0,
        }
        errors: List[str] = []

        try:
            # 1. Saved-search alerts
            alert_stats = self._run_search_alerts(check_time)
            stats["search_alert_letters"] = alert_stats.get("letters", 0)
            stats["search_alerts_failed"] = alert_stats.get("failed", 0)

            # 2. Price Snapshot Capture (hourly)
            snapshot_stats = self._run_price_snapshot_capture(check_time)
            stats["price_snapshots"] = snapshot_stats.get("captured", 0)

            # 3. Anomaly Detection (hourly)
            anomaly_stats = self._run_anomaly_detection(check_time)
            stats["anomaly_alerts"] = anomaly_stats.get("alerts_sent", 0)

            # 4. Buyer memory retention (hourly)
            purge_stats = self._run_buyer_memory_purge(check_time)
            stats["buyer_memory_purged"] = purge_stats.get("purged", 0)

            # 5. Retention of the conversations (hourly)
            chat_stats = self._run_chat_purge(check_time)
            stats["chats_purged"] = chat_stats.get("purged", 0)

            # 6. Retention of the connector log (daily)
            log_stats = self._run_connector_log_cleanup(check_time)
            stats["connector_logs_removed"] = log_stats.get("removed", 0)

        except Exception as e:
            logger.error("Scheduler run error: %s", sanitize_for_log(e))
            errors.append(str(e))

        # 7. The jobs of the extensions, whatever happened above
        self._run_extension_jobs(check_time)

        return {"stats": stats, "errors": errors}

    def _run_extension_jobs(self, now: datetime) -> None:
        """Run the jobs of the extensions that are due."""

        async def _run(job: extensions.Job) -> None:
            await job.run()

        for extension in extensions.load():
            for job in extension.jobs:
                key = (extension.name, job.name)
                last = self._last_extension_jobs.get(key)
                if last is not None and (now - last).total_seconds() < job.every_seconds:
                    continue
                # Noted before the run: a job that fails waits its interval too.
                self._last_extension_jobs[key] = now
                try:
                    asyncio.run(_run(job))
                # A cancelled job is not an Exception, and would end the thread.
                except (Exception, asyncio.CancelledError) as e:
                    logger.error(
                        "Job %s of extension %s failed: %s %s",
                        sanitize_for_log(job.name),
                        sanitize_for_log(extension.name),
                        type(e).__name__,
                        sanitize_for_log(e),
                    )

    def _run_search_alerts(self, now: datetime) -> Dict[str, int]:
        """Mail the owners of saved searches what is new to them."""
        catalogue = load_collection() if self._can_deliver else None
        if catalogue is None:
            return {}

        async def _run() -> Dict[str, int]:
            from db.database import standalone_session
            from services.search_alerts import run_search_alerts

            async with standalone_session() as session:
                return await run_search_alerts(
                    session, catalogue.properties, self._email_service, now.astimezone(UTC)
                )

        try:
            return asyncio.run(_run())
        except Exception as e:
            logger.error("Search alerts failed: %s", sanitize_for_log(e))
            return {"failed": 1}

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.run_pending()
            self._stop_event.wait(self._poll_interval_seconds)

    # -------------------------------------------------------------------------
    # Instant Alert Logic
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # Price Snapshot Capture (Price History & Trends)
    # -------------------------------------------------------------------------

    def _run_price_snapshot_capture(self, now: datetime) -> Dict[str, Any]:
        """
        Synchronous wrapper for price snapshot capture.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with capture results
        """
        # Check if we should run (hourly interval)
        if self._last_price_snapshot is not None:
            elapsed = (now - self._last_price_snapshot).total_seconds()
            if elapsed < self._price_snapshot_interval_seconds:
                return {"captured": 0, "skipped": 0, "reason": "interval_not_elapsed"}

        try:
            # Run async capture in new event loop
            loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(loop)
                stats = loop.run_until_complete(self._capture_price_snapshots_async(now))
                self._last_price_snapshot = now
                return stats
            finally:
                loop.close()
        except Exception as e:
            logger.error("Price snapshot capture failed: %s", sanitize_for_log(e))
            return {"captured": 0, "error": str(e)}

    async def _capture_price_snapshots_async(self, now: datetime) -> Dict[str, Any]:
        """
        Async implementation of price snapshot capture.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with capture results
        """
        try:
            from services.price_snapshot_service import get_price_snapshot_service

            service = get_price_snapshot_service()
            stats = await service.capture_all_property_prices(source="scheduled")

            logger.info(
                "Captured %s price snapshots (skipped: %s)",
                sanitize_for_log(stats.get("captured", 0)),
                sanitize_for_log(stats.get("skipped", 0)),
            )
            return stats

        except Exception as e:
            logger.error("Price snapshot async capture failed: %s", sanitize_for_log(e))
            return {"captured": 0, "error": str(e)}

    # -------------------------------------------------------------------------
    # Anomaly Detection (Market Anomaly Detection)
    # -------------------------------------------------------------------------

    def _run_anomaly_detection(self, now: datetime) -> Dict[str, Any]:
        """
        Synchronous wrapper for anomaly detection.

        Runs daily analysis to detect price spikes, drops, and unusual patterns.
        Sends alerts for high/critical severity anomalies.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with detection results
        """
        # Check if we should run (hourly interval)
        if self._last_anomaly_check is not None:
            elapsed = (now - self._last_anomaly_check).total_seconds()
            if elapsed < self._anomaly_check_interval_seconds:
                return {"alerts_sent": 0, "skipped": 0, "reason": "interval_not_elapsed"}

        try:
            # Run async detection in new event loop
            loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(loop)
                stats = loop.run_until_complete(self._run_anomaly_detection_async(now))
                self._last_anomaly_check = now
                return stats
            finally:
                loop.close()
        except Exception as e:
            logger.error("Anomaly detection failed: %s", sanitize_for_log(e))
            return {"alerts_sent": 0, "error": str(e)}

    async def _run_anomaly_detection_async(self, now: datetime) -> Dict[str, Any]:
        """
        Async implementation of anomaly detection.

        Uses AnomalyService to run daily analysis and send alerts
        for high/critical severity anomalies.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with detection results
        """
        try:
            from db.database import standalone_session
            from db.repositories import AnomalyRepository, PriceSnapshotRepository

            async with standalone_session() as session:
                anomaly_repo = AnomalyRepository(session)
                price_snapshot_repo = PriceSnapshotRepository(session)

                # Create anomaly service with alert manager
                am = AlertManager(
                    email_service=self._email_service,
                    storage_path=self._storage_path_alerts,
                )

                service = AnomalyService(
                    anomaly_repo=anomaly_repo,
                    price_snapshot_repo=price_snapshot_repo,
                    alert_manager=am,
                )

                # Run daily analysis
                stats = await service.run_daily_analysis()
                await session.commit()

                logger.info(
                    "Anomaly detection complete: %s anomalies found, %s alerts sent",
                    sanitize_for_log(stats.get("total_anomalies", 0)),
                    sanitize_for_log(stats.get("alerts_sent", 0)),
                )
                return stats

        except Exception as e:
            logger.error("Anomaly detection async failed: %s", sanitize_for_log(e))
            return {"alerts_sent": 0, "error": str(e)}

    # -------------------------------------------------------------------------
    # Buyer Memory Retention (the buyer's memory expires)
    # -------------------------------------------------------------------------

    def _run_buyer_memory_purge(self, now: datetime) -> Dict[str, Any]:
        """
        Synchronous wrapper for the buyer memory purge.

        A stored fact does not live forever: once its retention expired, the
        row goes. The purge is global - it is a retention job, not a user's
        request - and it touches only rows whose retention is over.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with the purge results
        """
        # Check if we should run (hourly interval)
        if self._last_buyer_memory_purge is not None:
            elapsed = (now - self._last_buyer_memory_purge).total_seconds()
            if elapsed < self._buyer_memory_purge_interval_seconds:
                return {"purged": 0, "skipped": 0, "reason": "interval_not_elapsed"}

        try:
            # Run async purge in new event loop
            loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(loop)
                stats = loop.run_until_complete(self._purge_buyer_memory_async())
                self._last_buyer_memory_purge = now
                return stats
            finally:
                loop.close()
        except Exception as e:
            logger.error("Buyer memory purge failed: %s", sanitize_for_log(e))
            return {"purged": 0, "error": str(e)}

    async def _purge_buyer_memory_async(self) -> Dict[str, Any]:
        """
        Async implementation of the buyer memory purge.

        Returns:
            Stats dictionary with the purge results
        """
        try:
            from db.database import standalone_session
            from services.buyer_memory_service import BuyerMemoryService

            # The expiry is judged in UTC: SQLite keeps no timezone on the
            # column, so the stored wall clock is the UTC one.
            cutoff = datetime.now(UTC)

            async with standalone_session() as session:
                service = BuyerMemoryService(session)
                purged = await service.purge_expired(cutoff)
                await session.commit()

            if purged:
                logger.info("Purged %s expired buyer memory facts", sanitize_for_log(purged))
            return {"purged": purged}

        except Exception as e:
            logger.error("Buyer memory purge async failed: %s", sanitize_for_log(e))
            return {"purged": 0, "error": str(e)}

    # -------------------------------------------------------------------------
    # Retention of the Conversations (what a person asked expires)
    # -------------------------------------------------------------------------

    def _run_chat_purge(self, now: datetime) -> Dict[str, Any]:
        """
        Delete the conversations and the stored questions past their retention.

        Args:
            now: Current timestamp

        Returns:
            Stats dictionary with the purge results
        """
        if self._last_chat_purge is not None:
            elapsed = (now - self._last_chat_purge).total_seconds()
            if elapsed < self._chat_purge_interval_seconds:
                return {"purged": 0, "skipped": 0, "reason": "interval_not_elapsed"}

        from config.settings import settings
        from services import chat_history

        if settings.chat_retention_days <= 0:
            return {"purged": 0, "skipped": 0, "reason": "no_retention"}

        try:
            purged = chat_history.purge(settings.chat_retention_days)
            self._last_chat_purge = now
        except Exception as e:
            logger.error("Purge of the conversations failed: %s", sanitize_for_log(e))
            return {"purged": 0, "error": str(e)}

        if purged:
            logger.info("Purged %s expired conversations and questions", purged)
        return {"purged": purged}

    def _run_connector_log_cleanup(self, now: datetime) -> Dict[str, int]:
        """Remove the files of the connector log past MCP_AUDIT_RETENTION_DAYS."""
        last = self._last_connector_log_cleanup
        if last is not None and (now - last).total_seconds() < self._connector_log_interval_seconds:
            return {"removed": 0}
        self._last_connector_log_cleanup = now

        from mcp.retention import MCPAuditRetention

        try:
            return {"removed": MCPAuditRetention().cleanup()["files_removed"]}
        except Exception as e:
            logger.error("Cleanup of the connector log failed: %s", sanitize_for_log(e))
            return {"removed": 0}
