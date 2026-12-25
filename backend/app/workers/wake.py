"""Wake a combined worker after a job is committed.

The flag is request-local. A wake before commit would let the worker miss the
row, so the finance session flushes the wake only after a successful commit.
"""

from contextvars import ContextVar
from threading import Event

_wake = Event()
_pending: ContextVar[bool] = ContextVar("ledgerguard_wake", default=False)


def request_wake() -> None:
    _pending.set(True)


def clear_wake() -> None:
    _pending.set(False)


def flush_wake() -> None:
    if _pending.get():
        _pending.set(False)
        _wake.set()


def wait_for_wake(stopping: Event, timeout: float) -> None:
    """Wait until a committed job, shutdown, or the idle timeout.

    The combined worker does not poll the database on a one-second loop while
    the queue is empty. A short slice keeps shutdown responsive.
    """
    deadline_slices = max(1, int(timeout / 0.25))
    for _ in range(deadline_slices):
        if stopping.is_set():
            return
        if _wake.wait(0.25):
            _wake.clear()
            return
    _wake.clear()
