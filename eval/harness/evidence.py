"""Structured evidence checks. Prose is not scored."""

from typing import Any

from eval.harness.metrics import ratio
from eval.harness.spec import EVIDENCE_FIELDS


def evaluate_evidence(
    predictions: list[dict[str, Any]],
    record_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    evidence_total = 0
    evidence_valid = 0
    allocation_total = 0
    allocation_supported = 0
    for prediction in predictions:
        claims = []
        for entry in prediction.get("evidence") or []:
            if entry.get("kind") == "allocation":
                claims.append((entry["record_id"], entry["invoice_id"], entry["amount_cents"]))
                continue
            evidence_total += 1
            record = record_by_id.get(entry.get("record_id"))
            field = entry.get("field")
            if record is not None and field in EVIDENCE_FIELDS and record.get(field) == entry.get("value"):
                evidence_valid += 1
        claim_set = set(claims)
        for group in prediction.get("groups") or []:
            for allocation in group.get("allocations") or []:
                allocation_total += 1
                key = (allocation["record_id"], allocation["invoice_id"], allocation["amount_cents"])
                if key in claim_set:
                    allocation_supported += 1
    return {
        "evidence_reference_validity": ratio(evidence_valid, evidence_total),
        "evidence_allocation_support": ratio(allocation_supported, allocation_total),
        "explanation_quality": {
            "status": "not_evaluated",
            "value": None,
            "reason": "Natural-language explanation quality has no deterministic checker in this phase.",
        },
    }
