"""Recovery events for a later audit log. Reasons are categories, not model text."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass
class ResilienceEvent:
    event_type: str
    run_id: str
    investigation_id: str
    event_id: str
    timestamp: str
    provider: str | None = None
    model: str | None = None
    error_category: str | None = None
    attempt: int | None = None
    remaining_budget: int | None = None
    circuit_state: str | None = None
    processing_mode: str | None = None
    checkpoint_id: str | None = None
    duration_ms: float | None = None
    reason: str | None = None
    operation_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def resilience_event(event_type: str, run_id: str, investigation_id: str, **extra: Any) -> ResilienceEvent:
    return ResilienceEvent(
        event_type=event_type,
        run_id=run_id,
        investigation_id=investigation_id,
        event_id="evt-" + uuid4().hex[:12],
        timestamp=datetime.now(timezone.utc).isoformat(),
        provider=extra.get("provider"),
        model=extra.get("model"),
        error_category=extra.get("error_category"),
        attempt=extra.get("attempt"),
        remaining_budget=extra.get("remaining_budget"),
        circuit_state=extra.get("circuit_state"),
        processing_mode=extra.get("processing_mode"),
        checkpoint_id=extra.get("checkpoint_id"),
        duration_ms=extra.get("duration_ms"),
        reason=extra.get("reason"),
        operation_id=extra.get("operation_id"),
    )
