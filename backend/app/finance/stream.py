"""Authenticated execution stream. Events are polled by sequence."""

import time
import uuid
from collections.abc import Callable, Iterator

from sqlalchemy.orm import Session

from app.finance.read import list_events

_TERMINAL = {"COMPLETED", "COMPLETED_WITH_REVIEW", "CANCELLED", "FAILED"}


def iter_events(
    session_factory: Callable[[], Session],
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    after: int,
    *,
    poll_seconds: float = 0.25,
    idle_seconds: float = 15.0,
) -> Iterator[str]:
    """Yield SSE frames until the run is terminal and the cursor is caught up."""
    started = time.monotonic()
    cursor = after
    while time.monotonic() - started < idle_seconds:
        session = session_factory()
        try:
            page = list_events(session, user_id, run_id, cursor, 100)
        finally:
            session.close()
        for item in page["items"]:
            cursor = int(item["sequence"])
            yield _frame(cursor, item)
        if page["run_status"] in _TERMINAL and not page["items"]:
            return
        if page["run_status"] in _TERMINAL:
            continue
        time.sleep(poll_seconds)
    return


def _frame(sequence: int, item: dict) -> str:
    import json

    body = json.dumps({"event_type": item["event_type"], "payload": item["payload"], "sequence": sequence})
    return f"id: {sequence}\nevent: {item['event_type']}\ndata: {body}\n\n"
