"""Execution events for a later activity view. They do not store record text or secrets."""

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class AgentEvent:
    run_id: str
    investigation_id: str
    agent: str
    event_type: str
    state: str
    timestamp: str
    duration_ms: float | None = None
    tool_name: str | None = None
    tool_summary: str | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    verdict: str | None = None
    outcome: str | None = None
    error_category: str | None = None
    budget_status: str = "within_budget"
    rule_id: str | None = None
    policy_version: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
