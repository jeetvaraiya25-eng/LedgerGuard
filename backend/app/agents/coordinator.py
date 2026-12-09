"""Policy gate. Agreement between agents does not authorize a final allocation."""

from dataclasses import dataclass

from app.matching.books import Books
from app.matching.models import Allocation, Decision, Record
from app.tools.finance import _allocations

INDISTINGUISHABLE = frozenset({"partial_or_amount_discrepancy", "partial_payment", "amount_discrepancy"})


@dataclass
class Coordination:
    decision: Decision
    outcome: str
    proposal_allocations: list[Allocation]
    accepted_allocations: list[Allocation]


def coordinate(
    decision: Decision,
    records: list[Record],
    proposal: dict | None,
    verdict: str | None,
    consumed: set[str],
    *,
    require_verifier: bool,
) -> Coordination:
    """Return the original decision, or a review-gated candidate that is not auto-resolved."""
    if proposal is None:
        return Coordination(decision, "unresolved", [], [])
    try:
        proposed = _allocations(
            {
                "allocation_record_ids": proposal.get("allocation_record_ids") or [],
                "allocation_invoice_ids": proposal.get("allocation_invoice_ids") or [],
                "allocation_amounts": proposal.get("allocation_amounts") or [],
            }
        ) if proposal.get("allocation_record_ids") else []
    except Exception:
        return Coordination(decision, "failed_investigation", [], [])
    case_ids = set(decision.record_ids)
    if any(item.record_id not in case_ids or item.invoice_id not in case_ids for item in proposed):
        return Coordination(decision, "failed_investigation", proposed, [])
    if any(item.record_id in consumed or item.invoice_id in consumed for item in proposed):
        return Coordination(decision, "conflicting_proposal", proposed, [])
    if decision.rule_id in INDISTINGUISHABLE or (decision.investigation or {}).get("investigation_type") in INDISTINGUISHABLE:
        return Coordination(decision, "insufficient_evidence", proposed, [])
    if decision.exception_type or decision.duplicate_record_ids:
        return Coordination(decision, "needs_human_review", proposed, [])
    if not proposed or proposal.get("next_action") != "propose_candidate":
        return Coordination(decision, "needs_human_review", proposed, [])
    if require_verifier and verdict != "SUPPORTED":
        return Coordination(decision, "needs_human_review", proposed, [])
    if not _financially_valid(records, proposed, consumed):
        return Coordination(decision, "failed_investigation", proposed, [])
    if require_verifier:
        updated = _candidate(decision, records, proposed, "Verified resolution candidate. Not a final allocation.")
        return Coordination(updated, "verified_candidate", proposed, proposed)
    updated = _candidate(decision, records, proposed, "Unverified investigator candidate. No independent verifier ran. Not a final allocation.")
    return Coordination(updated, "unverified_candidate", proposed, proposed)


def _financially_valid(records: list[Record], allocations: list[Allocation], consumed: set[str]) -> bool:
    by_id = {record.record_id: record for record in records}
    if any(item.record_id in consumed or item.invoice_id in consumed for item in allocations):
        return False
    if any(by_id[item.invoice_id].source_type != "invoice" for item in allocations):
        return False
    sources = {by_id[item.record_id].source_type for item in allocations}
    if "invoice" not in sources or not ({"bank_statement", "ledger"} & sources):
        return False
    if len({by_id[item.record_id].currency for item in allocations}) != 1:
        return False
    books = Books(records)
    record_ids = sorted({item.record_id for item in allocations} | {item.invoice_id for item in allocations})
    if any(record_id not in by_id for record_id in record_ids):
        return False
    return books.can_commit(record_ids, allocations)


def _candidate(decision: Decision, records: list[Record], allocations: list[Allocation], explanation: str) -> Decision:
    from app.matching.evidence import pack_evidence

    record_ids = list(decision.record_ids)
    return Decision(
        record_ids=record_ids,
        disposition="needs_review",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        groups=[
            {
                "allocations": [
                    {
                        "amount_cents": item.amount_cents,
                        "invoice_id": item.invoice_id,
                        "record_id": item.record_id,
                    }
                    for item in allocations
                ],
                "record_ids": record_ids,
            }
        ],
        outstanding_cents=0,
        discrepancy_cents=decision.discrepancy_cents,
        exception_type=decision.exception_type,
        duplicate_record_ids=list(decision.duplicate_record_ids),
        candidate_record_ids=list(decision.candidate_record_ids or record_ids),
        counted_once_cents=decision.counted_once_cents,
        rule_id=decision.rule_id,
        evidence=pack_evidence(records, allocations),
        explanation=explanation,
        investigation=decision.investigation,
    )
