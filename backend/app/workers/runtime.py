"""One-at-a-time reconciliation loop shared by the standalone and combined workers."""

from __future__ import annotations

import logging
from collections.abc import Callable
from threading import Event, Thread

from sqlalchemy.orm import Session

from app.config import Settings
from app.finance.execute import execute_claimed
from app.finance.jobs import Claim, claim_next, heartbeat
from app.workers.wake import wait_for_wake

logger = logging.getLogger(__name__)


def run_worker_loop(
    factory: Callable[[], Session],
    worker_id: str,
    provider: object | None,
    settings: Settings,
    stopping: Event,
    *,
    once: bool = False,
    poll_seconds: float = 1.0,
    idle_seconds: float | None = None,
    heartbeat_seconds: float = 30.0,
) -> None:
    """Claim and finish jobs until stopping is set.

    Only one job runs at a time. An empty queue backs off up to idle_seconds.
    """
    idle_cap = poll_seconds if idle_seconds is None else max(poll_seconds, idle_seconds)
    idle = max(0.2, poll_seconds)
    while not stopping.is_set():
        session = factory()
        try:
            claim = claim_next(session, worker_id)
        except Exception as exc:
            logger.warning("Worker claim failed type=%s", type(exc).__name__)
            claim = None
        finally:
            session.close()
        if claim is None:
            if once:
                return
            wait_for_wake(stopping, idle)
            idle = min(idle_cap, idle * 2)
            continue
        idle = max(0.2, poll_seconds)
        _execute_with_heartbeat(factory, claim, provider, settings, heartbeat_seconds)
        if once:
            return


def _execute_with_heartbeat(
    factory: Callable[[], Session],
    claim: Claim,
    provider: object | None,
    settings: Settings,
    heartbeat_seconds: float,
) -> None:
    stop = Event()

    def beat() -> None:
        while not stop.wait(max(1.0, heartbeat_seconds)):
            session = factory()
            try:
                heartbeat(session, claim)
            except Exception as exc:
                logger.warning("Worker heartbeat failed type=%s", type(exc).__name__)
            finally:
                session.close()

    thread = Thread(target=beat, name="ledgerguard-heartbeat", daemon=True)
    thread.start()
    try:
        execute_claimed(factory, claim, provider, settings=settings)
    finally:
        stop.set()
        thread.join(timeout=2)
