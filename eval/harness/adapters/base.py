"""Adapter contract. Implementations receive input records and no labels."""

from typing import Any, Protocol


class AdapterRequest:
    """Public inputs for one dataset. This object has no ground truth."""

    def __init__(self, records: dict[str, list[dict[str, Any]]], manifest: dict[str, Any]) -> None:
        self.records = records
        self.manifest = manifest


class ReconciliationAdapter(Protocol):
    name: str
    version: str

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        """Return a prediction document from inputs only."""


def run_processing(mode: str, status: str = "completed") -> dict[str, Any]:
    return {
        "duration_ms": None,
        "failed_count": 0,
        "fallbacks": 0,
        "mode": mode,
        "model": None,
        "retries": 0,
        "status": status,
        "timeouts": 0,
    }


def item_processing(mode: str, status: str = "completed") -> dict[str, Any]:
    return {"duration_ms": None, "mode": mode, "status": status}


def escalation(record_id: str, prediction_id: str, mode: str) -> dict[str, Any]:
    return {
        "auto_resolved": False,
        "candidate_record_ids": [],
        "confidence": None,
        "counted_once_cents": 0,
        "discrepancy_cents": 0,
        "disposition": "needs_review",
        "duplicate_record_ids": [],
        "evidence": [],
        "exception_type": None,
        "explanation": None,
        "groups": [],
        "lifecycle": "escalated",
        "outstanding_cents": 0,
        "prediction_id": prediction_id,
        "processing": item_processing(mode),
        "record_ids": [record_id],
        "review_required": True,
        "unmatched_record_ids": [],
    }
