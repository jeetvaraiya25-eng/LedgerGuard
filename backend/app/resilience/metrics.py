"""Resilience counters. An escalated case is not a successful match."""

from typing import Any


def summarize(run: Any, elapsed_ms: float) -> dict[str, Any]:
    decisions = list(getattr(run, "decisions", []))
    record_ids = [record_id for decision in decisions for record_id in decision.record_ids]
    authorized = [decision for decision in decisions if decision.auto_resolved]
    return {
        "authorized_allocations": len(authorized),
        "avoided_calls": getattr(run, "avoided_calls", 0),
        "circuit_opens": getattr(run, "circuit_opens", 0),
        "completed": not getattr(run, "interrupted", False),
        "degraded": getattr(run, "processing_mode", "NORMAL") != "NORMAL",
        "duplicate_record_ids": len(record_ids) - len(set(record_ids)),
        "elapsed_ms": elapsed_ms,
        "failovers": getattr(run, "failovers", 0),
        "interrupted": getattr(run, "interrupted", False),
        "model_calls": getattr(run, "model_calls", 0),
        "processing_mode": getattr(run, "processing_mode", "NORMAL"),
        "records": len(record_ids),
        "retries": getattr(run, "retries", 0),
        "unaccounted_duplicate_count": len(record_ids) - len(set(record_ids)),
    }
