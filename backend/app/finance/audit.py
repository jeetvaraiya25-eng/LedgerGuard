"""Append-only audit rows. Metadata is sanitized before it is stored."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.database.finance import AuditEvent

_DROP = {
    "api_key",
    "authorization",
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "reasoning",
    "thought",
    "thoughts",
}


def sanitize(value: Any, depth: int = 0) -> Any:
    """Keep small structured values and drop secret-like fields."""
    if depth > 4:
        return None
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if not isinstance(key, str) or key.lower() in _DROP or any(part in key.lower() for part in ("token", "secret", "password")):
                continue
            cleaned[key] = sanitize(item, depth + 1)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item, depth + 1) for item in value[:50]]
    if isinstance(value, bool) or value is None or type(value) is int:
        return value
    if isinstance(value, str):
        lowered = value.lower()
        if "bearer " in lowered or "api_key" in lowered or lowered.startswith("sk-"):
            return None
        return value[:500]
    return None


def add_audit(
    session: Session,
    *,
    workspace_id: UUID,
    event_type: str,
    resource_type: str,
    actor_type: str,
    actor_id: str | None = None,
    run_id: UUID | None = None,
    resource_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    correlation_id: UUID | None = None,
) -> None:
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            run_id=run_id,
            actor_type=actor_type,
            actor_id=actor_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=sanitize(metadata or {}),
            correlation_id=correlation_id,
        )
    )
