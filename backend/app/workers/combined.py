"""Optional in-process worker for a single free web service.

The standalone process remains available. Combined mode starts one thread and
refuses a second start in the same process.
"""

from __future__ import annotations

import logging
import uuid
from threading import Event, Lock, Thread

from app.config import Settings
from app.database.connection import create_db_engine
from app.finance.execute import session_factory_for
from app.workers.__main__ import _provider
from app.workers.runtime import run_worker_loop

logger = logging.getLogger(__name__)

_lock = Lock()
_thread: Thread | None = None
_stopping: Event | None = None


def combined_worker_running() -> bool:
    return _thread is not None and _thread.is_alive()


def start_combined_worker(settings: Settings) -> None:
    """Start the bounded worker when combined mode is enabled."""
    global _thread, _stopping
    if not settings.combined_worker:
        return
    if not settings.is_configured(settings.database_url):
        logger.warning("Combined worker was not started because the database is unset.")
        return
    provider = _provider(settings)
    with _lock:
        if _thread is not None and _thread.is_alive():
            return
        engine = create_db_engine(settings)
        factory = session_factory_for(engine)
        stopping = Event()
        worker_id = f"combined-{uuid.uuid4().hex[:8]}"
        thread = Thread(
            target=run_worker_loop,
            kwargs={
                "factory": factory,
                "worker_id": worker_id,
                "provider": provider,
                "settings": settings,
                "stopping": stopping,
                "poll_seconds": settings.worker_poll_seconds,
                "idle_seconds": settings.worker_idle_seconds,
                "heartbeat_seconds": settings.worker_heartbeat_seconds,
            },
            name="ledgerguard-combined-worker",
            daemon=True,
        )
        _stopping = stopping
        _thread = thread
        thread.start()
        logger.info("Combined reconciliation worker started")


def stop_combined_worker(timeout: float = 25.0) -> None:
    """Stop claiming new jobs and wait for the current job to finish."""
    global _thread, _stopping
    with _lock:
        stopping = _stopping
        thread = _thread
    if stopping is not None:
        stopping.set()
    if thread is not None:
        thread.join(timeout=timeout)
        if thread.is_alive():
            logger.warning("Combined worker did not finish before shutdown timeout")
    with _lock:
        if _thread is thread:
            _thread = None
            _stopping = None
