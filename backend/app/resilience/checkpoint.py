"""Versioned checkpoints. JSON only. A claimed grant is rechecked before it is restored."""

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.integrity.policy import assess
from app.integrity.source import snapshot
from app.matching.config import MatchConfig
from app.matching.models import Allocation, Decision

SCHEMA_VERSION = "checkpoint-v1"
_FORBIDDEN = ("api_key", "bearer ", "password", "secret")


class CheckpointError(ValueError):
    def __init__(self, category: str) -> None:
        self.category = category
        super().__init__(category)


def dataset_fingerprint(bank: list[dict[str, Any]], ledger: list[dict[str, Any]], invoices: list[dict[str, Any]]) -> str:
    payload = json.dumps({"bank": bank, "ledger": ledger, "invoices": invoices}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assert_clean(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, sort_keys=True).lower()
    for token in _FORBIDDEN:
        if token in text:
            raise CheckpointError("secret")


def build_checkpoint(
    *,
    run_id: str,
    fingerprint: str,
    stage: str,
    completed: list[dict[str, Any]],
    pending: list[str],
    grants: list[dict[str, Any]],
    ready: list[dict[str, Any]],
    mode: str,
    model_calls_used: int,
    retries_used: int,
    version: int,
) -> dict[str, Any]:
    payload = {
        "checkpoint_id": f"ckpt-{run_id}-{version}",
        "completed": completed,
        "dataset_fingerprint": fingerprint,
        "grants": grants,
        "mode": mode,
        "model_calls_used": model_calls_used,
        "pending": pending,
        "ready": ready,
        "retries_used": retries_used,
        "run_id": run_id,
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "version": version,
    }
    assert_clean(payload)
    return payload


def validate_checkpoint(payload: Any, fingerprint: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise CheckpointError("corrupt")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise CheckpointError("schema")
    if payload.get("dataset_fingerprint") != fingerprint:
        raise CheckpointError("fingerprint_mismatch")
    for key in ("checkpoint_id", "run_id", "stage", "completed", "pending", "grants", "ready"):
        if key not in payload:
            raise CheckpointError("schema")
    assert_clean(payload)
    return payload


def revalidate_grants(
    payload: dict[str, Any],
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    config: MatchConfig | None = None,
) -> dict[str, Decision]:
    """Rebuild authorized decisions from source rows. The checkpoint flag is not proof."""
    active = config or MatchConfig()
    source = snapshot(bank, ledger, invoices, active)
    restored: dict[str, Decision] = {}
    consumed: set[str] = set()
    for grant in payload.get("grants", []):
        record_ids = list(grant.get("record_ids") or [])
        allocations = []
        for item in grant.get("allocations") or []:
            if not isinstance(item, dict):
                raise CheckpointError("authorization_rejected")
            allocations.append(Allocation(str(item.get("record_id")), str(item.get("invoice_id")), int(item.get("amount_cents"))))
        decision = Decision(
            record_ids=record_ids,
            disposition="needs_review",
            lifecycle="escalated",
            auto_resolved=False,
            review_required=True,
            groups=[],
        )
        blocked = set(source.invalid_ids) | set(source.duplicate_ids) | consumed
        free = (set(source.records) - consumed) | set(record_ids)
        assessment = assess(allocations, source.records, free, blocked, active, require_verifier=False)
        if not assessment.eligible:
            raise CheckpointError("authorization_rejected")
        from app.integrity.engine import _authorized_decision

        restored["inv-" + "-".join(record_ids)] = _authorized_decision(decision, allocations, source.records, assessment)
        consumed.update(record_ids)
    return restored


@dataclass
class MemoryCheckpointStore:
    items: dict[str, dict[str, Any]] = field(default_factory=dict)

    def save(self, payload: dict[str, Any]) -> str:
        assert_clean(payload)
        self.items[payload["checkpoint_id"]] = json.loads(json.dumps(payload))
        return payload["checkpoint_id"]

    def load(self, checkpoint_id: str) -> dict[str, Any]:
        try:
            return json.loads(json.dumps(self.items[checkpoint_id]))
        except KeyError as exc:
            raise CheckpointError("missing") from exc


@dataclass
class FileCheckpointStore:
    directory: Path

    def save(self, payload: dict[str, Any]) -> str:
        assert_clean(payload)
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / f"{payload['checkpoint_id']}.json"
        temporary = self.directory / f".{payload['checkpoint_id']}.json.tmp"
        encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, encoded)
        finally:
            os.close(fd)
        os.replace(temporary, target)
        os.chmod(target, 0o600)
        return payload["checkpoint_id"]

    def load(self, checkpoint_id: str) -> dict[str, Any]:
        path = self.directory / f"{checkpoint_id}.json"
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise CheckpointError("missing") from exc
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CheckpointError("corrupt") from exc
        if not isinstance(payload, dict):
            raise CheckpointError("corrupt")
        return payload
