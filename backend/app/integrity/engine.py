"""Run-level gate. Only this module turns a proposal into an authorized resolution."""

import time
from dataclasses import dataclass
from typing import Any

from app.integrity.arithmetic import Ledger, allocations_of
from app.integrity.policy import assess
from app.integrity.schema import POLICY_VERSION, GateResult, IntegrityEvent, IntegrityVerdict
from app.integrity.source import snapshot
from app.matching.config import MatchConfig
from app.matching.evidence import pack_evidence
from app.matching.models import Allocation, Decision


@dataclass
class ProposalReview:
    """An integrity reading that has not been committed."""

    decision: Decision
    allocations: list[Allocation] | None
    assessment: Any
    events: list[IntegrityEvent]
    eligible: bool
    duration_ms: float
    proposal_id: str


def gate_deterministic(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    decisions: list[Decision],
    config: MatchConfig | None = None,
) -> GateResult:
    """Re-check automatic matcher decisions. A failure does not keep the automatic flag."""
    started = time.perf_counter()
    active = config or MatchConfig()
    source = snapshot(bank, ledger, invoices, active)
    books = Ledger(source.records)
    blocked = set(source.invalid_ids) | set(source.duplicate_ids)
    reserved = {record_id for decision in decisions if decision.auto_resolved for record_id in decision.record_ids}
    result = GateResult(decisions=[])
    result.events.append(_event("source_evidence_validated", "run", [], "source_snapshot", "NEEDS_REVIEW", "Input rows were re-read."))
    for decision in decisions:
        proposal_id = _proposal_id(decision.record_ids)
        result.events.append(_event("integrity_verification_started", proposal_id, decision.record_ids, "gate", "NEEDS_REVIEW", "Deterministic decision."))
        if not decision.auto_resolved:
            result.decisions.append(decision)
            result.events.append(_event("human_review_required", proposal_id, decision.record_ids, decision.rule_id or "review", "NEEDS_REVIEW", "Not an automatic settlement."))
            continue
        allocations = allocations_of(decision.groups)
        free = (set(source.records) - books.used - (reserved - set(decision.record_ids))) | set(decision.record_ids)
        assessment = assess(allocations, source.records, free, blocked, active)
        record_ids = list(decision.record_ids)
        if assessment.eligible and books.commit(record_ids, allocations):
            result.decisions.append(decision)
            result.committed_ids.update(record_ids)
            result.authorized += 1
            result.verdicts.append(_verdict(proposal_id, decision.record_ids, assessment))
            result.events.append(_event("financial_arithmetic_validated", proposal_id, record_ids, assessment.rule_ids[0] if assessment.rule_ids else "arithmetic", "RESOLVED_AUTO", "Totals and directions recomputed."))
            result.events.append(_event("integrity_verification_passed", proposal_id, record_ids, "pass", "RESOLVED_AUTO", "Evidence pattern accepted."))
            result.events.append(_event("authorization_granted", proposal_id, record_ids, POLICY_VERSION, "RESOLVED_AUTO", "Deterministic settlement authorized."))
            continue
        result.decisions.append(_downgrade(decision))
        result.denied += 1
        result.verdicts.append(_verdict(proposal_id, decision.record_ids, assessment))
        result.events.extend(_denial_events(proposal_id, decision.record_ids, assessment))
    _account(source.records, result)
    result.duration_ms = (time.perf_counter() - started) * 1000
    return result


def review_proposal(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    decision: Decision,
    proposal: dict[str, Any] | None,
    verifier_verdict: str | None,
    *,
    require_verifier: bool,
    consumed: set[str],
    config: MatchConfig | None = None,
) -> ProposalReview:
    """Read a proposal. This does not commit an allocation."""
    started = time.perf_counter()
    active = config or MatchConfig()
    source = snapshot(bank, ledger, invoices, active)
    proposal_id = _proposal_id(decision.record_ids)
    events = [_event("integrity_verification_started", proposal_id, decision.record_ids, "proposal", "NEEDS_REVIEW", "AI proposal.")]
    parsed = _proposal_allocations(proposal)
    if parsed is None:
        assessment = _invalid("malformed_allocation")
        return ProposalReview(decision, None, assessment, events, False, (time.perf_counter() - started) * 1000, proposal_id)
    case_ids = set(decision.record_ids)
    if any(item.record_id not in case_ids or item.invoice_id not in case_ids for item in parsed):
        assessment = _invalid("allocation_outside_group")
        return ProposalReview(decision, None, assessment, events, False, (time.perf_counter() - started) * 1000, proposal_id)
    blocked = set(source.invalid_ids) | set(source.duplicate_ids) | set(consumed)
    free = (set(source.records) - set(consumed)) | case_ids
    claimed_outstanding = proposal.get("outstanding_cents") if isinstance(proposal, dict) and isinstance(proposal.get("outstanding_cents"), int) else None
    claimed_discrepancy = proposal.get("discrepancy_cents") if isinstance(proposal, dict) and isinstance(proposal.get("discrepancy_cents"), int) else None
    assessment = assess(
        parsed,
        source.records,
        free,
        blocked,
        active,
        claimed_outstanding=claimed_outstanding,
        claimed_discrepancy=claimed_discrepancy,
        require_verifier=require_verifier,
        verifier_verdict=verifier_verdict,
    )
    return ProposalReview(
        decision,
        parsed,
        assessment,
        events,
        assessment.eligible,
        (time.perf_counter() - started) * 1000,
        proposal_id,
    )


def authorize_proposal(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    decision: Decision,
    proposal: dict[str, Any] | None,
    verifier_verdict: str | None,
    *,
    require_verifier: bool,
    consumed: set[str],
    config: MatchConfig | None = None,
) -> GateResult:
    """Authorize one AI proposal. Refusal leaves the supplied decision unchanged."""
    review = review_proposal(
        bank,
        ledger,
        invoices,
        decision,
        proposal,
        verifier_verdict,
        require_verifier=require_verifier,
        consumed=consumed,
        config=config,
    )
    return _finish_one(bank, ledger, invoices, review, consumed, config)


def settle_proposals(
    reviews: list[ProposalReview],
    bank: list[dict[str, Any]],
    ledger_rows: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    consumed: set[str],
    config: MatchConfig | None = None,
) -> list[GateResult]:
    """Commit eligible proposals only when they do not share a record.

    Two eligible proposals that need the same record are both withheld.
    Arrival order does not choose a winner. Existing committed ids stay blocked.
    """
    conflicted = _conflict_indexes(reviews)
    results = []
    for index, review in enumerate(reviews):
        if index in conflicted and review.eligible:
            review.assessment.eligible = False
            review.assessment.verdict = "CONFLICTING_EVIDENCE"
            review.assessment.outcome = "NEEDS_REVIEW"
            review.assessment.failed.append("competing_proposal")
            review.assessment.next_action = "human_review"
            review.eligible = False
        result = _finish_one(bank, ledger_rows, invoices, review, consumed, config)
        if result.authorized:
            consumed.update(result.committed_ids)
        results.append(result)
    return results


def _conflict_indexes(reviews: list[ProposalReview]) -> set[int]:
    owner: dict[str, int] = {}
    conflicted: set[int] = set()
    for index, review in enumerate(reviews):
        if not review.eligible:
            continue
        for record_id in review.decision.record_ids:
            previous = owner.get(record_id)
            if previous is None:
                owner[record_id] = index
            else:
                conflicted.add(previous)
                conflicted.add(index)
    return conflicted


def _finish_one(
    bank: list[dict[str, Any]],
    ledger_rows: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    review: ProposalReview,
    consumed: set[str],
    config: MatchConfig | None,
) -> GateResult:
    active = config or MatchConfig()
    source = snapshot(bank, ledger_rows, invoices, active)
    decision = review.decision
    result = GateResult(decisions=[decision], events=list(review.events), duration_ms=review.duration_ms)
    assessment = review.assessment
    if not review.eligible or review.allocations is None:
        result.denied += 1
        result.verdicts.append(_verdict(review.proposal_id, decision.record_ids, assessment))
        result.events.extend(_denial_events(review.proposal_id, decision.record_ids, assessment))
        return result
    books = Ledger(source.records)
    for record_id in consumed:
        if record_id in books.records:
            books.used.add(record_id)
    shot = books.snapshot()
    if not books.commit(list(decision.record_ids), review.allocations):
        books.restore(shot)
        assessment.eligible = False
        assessment.verdict = "CONFLICTING_EVIDENCE"
        assessment.outcome = "REJECTED"
        assessment.failed.append("commit_rejected")
        assessment.next_action = "human_review"
        result.denied += 1
        result.verdicts.append(_verdict(review.proposal_id, decision.record_ids, assessment))
        result.events.extend(_denial_events(review.proposal_id, decision.record_ids, assessment))
        return result
    authorized = _authorized_decision(decision, review.allocations, source.records, assessment)
    result.decisions = [authorized]
    result.committed_ids = set(decision.record_ids)
    result.authorized = 1
    result.verdicts.append(_verdict(review.proposal_id, decision.record_ids, assessment))
    result.events.append(_event("financial_arithmetic_validated", review.proposal_id, decision.record_ids, "arithmetic", "RESOLVED_AUTO", "Proposal totals recomputed."))
    result.events.append(_event("integrity_verification_passed", review.proposal_id, decision.record_ids, assessment.rule_ids[0] if assessment.rule_ids else "pass", "RESOLVED_AUTO", "Proposal evidence accepted."))
    result.events.append(_event("authorization_granted", review.proposal_id, decision.record_ids, POLICY_VERSION, "RESOLVED_AUTO", "Authorized inside this run. No payment was sent."))
    return result


def _proposal_allocations(proposal: dict[str, Any] | None) -> list[Allocation] | None:
    if not proposal or not proposal.get("allocation_record_ids"):
        return []
    records = proposal.get("allocation_record_ids")
    invoices = proposal.get("allocation_invoice_ids")
    amounts = proposal.get("allocation_amounts")
    if not isinstance(records, list) or not isinstance(invoices, list) or not isinstance(amounts, list):
        return None
    if len(records) != len(invoices) or len(records) != len(amounts):
        return None
    built: list[Allocation] = []
    for record_id, invoice_id, amount in zip(records, invoices, amounts, strict=True):
        if not isinstance(record_id, str) or not isinstance(invoice_id, str) or type(amount) is not int or isinstance(amount, bool):
            return None
        built.append(Allocation(record_id, invoice_id, amount))
    return built


def _authorized_decision(decision: Decision, allocations: list[Allocation], records: dict, assessment) -> Decision:
    chosen = [records[record_id] for record_id in decision.record_ids if record_id in records]
    return Decision(
        record_ids=list(decision.record_ids),
        disposition="matched",
        lifecycle="resolved",
        auto_resolved=True,
        review_required=False,
        groups=[
            {
                "allocations": [
                    {"amount_cents": item.amount_cents, "invoice_id": item.invoice_id, "record_id": item.record_id}
                    for item in allocations
                ],
                "record_ids": list(decision.record_ids),
            }
        ],
        outstanding_cents=assessment.outstanding_cents,
        discrepancy_cents=0,
        rule_id=assessment.rule_ids[0] if assessment.rule_ids else "integrity",
        evidence=pack_evidence(chosen, allocations),
        explanation=f"Authorized by {POLICY_VERSION}. This is an internal reconciliation decision, not a payment.",
        investigation=decision.investigation,
    )


def _downgrade(decision: Decision) -> Decision:
    return Decision(
        record_ids=list(decision.record_ids),
        disposition="needs_review",
        lifecycle="escalated",
        auto_resolved=False,
        review_required=True,
        groups=[],
        outstanding_cents=decision.outstanding_cents,
        discrepancy_cents=decision.discrepancy_cents,
        exception_type=decision.exception_type,
        duplicate_record_ids=list(decision.duplicate_record_ids),
        candidate_record_ids=list(decision.candidate_record_ids or decision.record_ids),
        counted_once_cents=decision.counted_once_cents,
        rule_id=decision.rule_id,
        evidence=list(decision.evidence),
        explanation=f"Integrity {POLICY_VERSION} did not authorize this settlement.",
        investigation=decision.investigation,
    )


def _invalid(reason: str):
    from app.integrity.policy import Assessment

    return Assessment(verdict="INVALID_PROPOSAL", outcome="REJECTED", eligible=False, failed=[reason], next_action="human_review")


def _verdict(proposal_id: str, record_ids: list[str], assessment) -> IntegrityVerdict:
    return IntegrityVerdict(
        verification_id="ver-" + proposal_id,
        proposal_id=proposal_id,
        verdict=assessment.verdict,
        rule_ids=list(assessment.rule_ids),
        passed_checks=list(assessment.passed),
        failed_checks=list(assessment.failed),
        warning_checks=list(assessment.warnings),
        record_ids=list(record_ids),
        expected=dict(assessment.expected),
        actual=dict(assessment.actual),
        discrepancy_cents=assessment.discrepancy_cents,
        evidence_refs=list(assessment.rule_ids),
        next_action=assessment.next_action,
        authorization_eligible=assessment.eligible,
        policy_version=POLICY_VERSION,
        outcome=assessment.outcome,
    )


def _denial_events(proposal_id: str, record_ids: list[str], assessment) -> list[IntegrityEvent]:
    events = []
    failed = set(assessment.failed)
    if failed & {"over_allocation", "unbalanced_sources", "direction", "currency", "cash_totals", "outstanding_claim", "discrepancy_claim"}:
        events.append(_event("financial_arithmetic_validated", proposal_id, record_ids, "arithmetic", assessment.outcome, "Recomputed totals did not support the proposal."))
    if failed & {"competing_candidate", "competing_partial", "competing_proposal", "split_not_unique", "batch_not_unique", "commit_rejected", "blocked_record", "repeated_allocation"}:
        events.append(_event("allocation_conflict_detected", proposal_id, record_ids, "allocation", assessment.outcome, "The proposal conflicts with available amounts or another candidate."))
    if failed & {"reference_or_party", "partial_without_explicit_evidence", "partial_not_linked", "unsupported_shape", "date_window", "counterparty", "verifier_required"}:
        events.append(_event("unsupported_evidence_detected", proposal_id, record_ids, "evidence", assessment.outcome, "The source rows do not support authorization."))
    events.append(_event("integrity_verification_failed", proposal_id, record_ids, assessment.failed[0] if assessment.failed else "fail", assessment.outcome, "Authorization denied."))
    events.append(_event("authorization_denied", proposal_id, record_ids, POLICY_VERSION, assessment.outcome, "The proposal stays in review."))
    if assessment.outcome == "NEEDS_REVIEW":
        events.append(_event("human_review_required", proposal_id, record_ids, "review", "NEEDS_REVIEW", "A person still has to decide."))
    return events


def _account(records: dict, result: GateResult) -> None:
    seen: list[str] = []
    for decision in result.decisions:
        seen.extend(decision.record_ids)
    if sorted(seen) != sorted(records):
        result.events.append(_event("integrity_verification_failed", "run", sorted(set(records) - set(seen)), "accountability", "GAP", "Not every input record is in a decision."))


def _proposal_id(record_ids: list[str]) -> str:
    return "pro-" + "-".join(record_ids)


def _event(event_type: str, proposal_id: str, record_ids: list[str], rule_id: str, outcome: str, detail: str) -> IntegrityEvent:
    return IntegrityEvent(event_type=event_type, proposal_id=proposal_id, record_ids=list(record_ids), rule_id=rule_id, outcome=outcome, detail=detail)
