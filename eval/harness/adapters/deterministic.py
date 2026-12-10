"""Phase 7 adapter for the production deterministic matcher.

The matcher receives input records only. Ground-truth labels are not passed in.
"""

import sys
from pathlib import Path
from typing import Any

_BACKEND = Path(__file__).resolve().parents[3] / "backend"
if _BACKEND.is_dir() and str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.integrity import POLICY_VERSION, gate_deterministic
from app.matching import reconcile
from eval.harness.adapters.base import AdapterRequest, item_processing, run_processing

ADAPTER_NAME = "deterministic"
ADAPTER_VERSION = "1.0.0"


class DeterministicAdapter:
    name = ADAPTER_NAME
    version = ADAPTER_VERSION

    def reconcile(self, request: AdapterRequest) -> dict[str, Any]:
        outcome = reconcile(
            request.records["bank_statement"],
            request.records["ledger"],
            request.records["invoice"],
        )
        gated = gate_deterministic(
            request.records["bank_statement"],
            request.records["ledger"],
            request.records["invoice"],
            outcome.decisions,
        )
        predictions = [
            _prediction(decision, f"prd-det-{number:06d}")
            for number, decision in enumerate(gated.decisions, start=1)
        ]
        processing = run_processing("deterministic")
        processing["integrity"] = {
            "authorized": gated.authorized,
            "denied": gated.denied,
            "duration_ms": gated.duration_ms,
            "policy_version": POLICY_VERSION,
        }
        return {
            "adapter": {"name": self.name, "role": "reference", "version": self.version},
            "predictions": predictions,
            "processing": processing,
            "schema_version": 1,
        }


def _prediction(decision: Any, prediction_id: str) -> dict[str, Any]:
    return {
        "auto_resolved": decision.auto_resolved,
        "candidate_record_ids": list(decision.candidate_record_ids),
        "confidence": None,
        "counted_once_cents": decision.counted_once_cents,
        "discrepancy_cents": decision.discrepancy_cents,
        "disposition": decision.disposition,
        "duplicate_record_ids": list(decision.duplicate_record_ids),
        "evidence": list(decision.evidence),
        "exception_type": decision.exception_type,
        "explanation": decision.explanation,
        "groups": decision.groups,
        "lifecycle": decision.lifecycle,
        "outstanding_cents": decision.outstanding_cents,
        "prediction_id": prediction_id,
        "processing": item_processing("deterministic"),
        "record_ids": list(decision.record_ids),
        "review_required": decision.review_required,
        "unmatched_record_ids": list(decision.unmatched_record_ids),
    }
