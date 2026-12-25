"""Human review. A reviewer cannot bypass hard financial invariants."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.finance import FinancialAllocation, ReconciliationDecision, ReconciliationRun, ReviewDecision, ReviewRequest
from app.exceptions import AppError
from app.finance.audit import add_audit
from app.finance.datasets import latest_completed_run_for_dataset, lock_dataset_row, workspace_for
from app.finance.errors import flush
from app.finance.persist import _event, load_sources
from app.integrity.engine import review_proposal
from app.matching.models import Decision

_ACTIONS = {
    "approve": "APPROVED",
    "reject": "REJECTED",
    "needs_investigation": "NEEDS_INVESTIGATION",
    "unresolved": "UNRESOLVED",
}
_HARD = {
    "malformed_allocation",
    "allocation_outside_group",
    "repeated_allocation",
    "non_positive_allocation",
    "unknown_record",
    "unknown_invoice",
    "blocked_record",
    "currency",
    "unbalanced_sources",
    "direction",
    "over_allocation",
    "cash_totals",
    "commit_rejected",
    "outstanding_claim",
    "discrepancy_claim",
    "competing_partial",
    "competing_proposal",
    "missing_source",
    "no_allocation",
}
_SOFT = {
    "partial_not_linked",
    "partial_without_explicit_evidence",
    "reference_or_party",
    "date_window",
    "verifier_required",
}


def decide_review(
    session: Session,
    user_id: uuid.UUID,
    review_id: uuid.UUID,
    action: str,
    comment: str,
    proposal: dict[str, Any] | None,
) -> dict[str, Any]:
    review = session.scalar(select(ReviewRequest).where(ReviewRequest.id == review_id).with_for_update())
    if review is None:
        raise AppError(code="not_found", message="Review was not found.", status_code=404)
    workspace_for(session, user_id, review.workspace_id)
    if review.status != "OPEN":
        raise AppError(code="conflict", message="This review has already been decided.", status_code=409)
    if not isinstance(action, str) or action not in _ACTIONS:
        raise AppError(code="validation_error", message="A review action must be selected explicitly.", status_code=422)
    text = comment.strip()
    if len(text) < 12:
        raise AppError(code="validation_error", message="A review comment must explain the decision.", status_code=422)
    run = session.scalar(select(ReconciliationRun).where(ReconciliationRun.id == review.run_id).with_for_update())
    decision = session.get(ReconciliationDecision, review.decision_id)
    if run is None or decision is None or decision.workspace_id != review.workspace_id:
        raise AppError(code="conflict", message="The review is no longer consistent.", status_code=409)
    lock_dataset_row(session, run.dataset_id)
    latest = latest_completed_run_for_dataset(session, run.dataset_id)
    if latest is None or latest.id != run.id or run.status not in {"COMPLETED", "COMPLETED_WITH_REVIEW"}:
        raise AppError(
            code="conflict",
            message="This review belongs to a superseded reconciliation run and is read-only.",
            status_code=409,
        )
    if action == "approve":
        _approve(session, review, run, decision, proposal or {}, text, user_id)
    review.status = _ACTIONS[action]
    session.add(
        ReviewDecision(
            review_id=review.id,
            workspace_id=review.workspace_id,
            reviewer_id=user_id,
            action=action,
            comment=text,
        )
    )
    add_audit(
        session,
        workspace_id=review.workspace_id,
        event_type="review_decided",
        resource_type="review_request",
        actor_type="user",
        actor_id=str(user_id),
        run_id=review.run_id,
        resource_id=str(review.id),
        correlation_id=run.correlation_id,
        metadata={"action": action},
    )
    _event(session, run, "review_decided", {"action": action, "review_id": str(review.id)})
    flush(session)
    return {
        "id": str(review.id),
        "status": review.status,
        "action": action,
        "authorization_source": decision.authorization_source,
        "human_authorized": decision.human_authorized,
        "auto_resolved": decision.auto_resolved,
    }


def _approve(session, review, run, decision, proposal: dict[str, Any], comment: str, user_id: uuid.UUID) -> None:
    session.scalars(
        select(FinancialAllocation).where(FinancialAllocation.run_id == run.id).with_for_update()
    ).all()
    consumed = set(
        session.scalars(select(FinancialAllocation.record_id).where(FinancialAllocation.run_id == run.id)).all()
    )
    sources = load_sources(session, run.dataset_id, run.workspace_id)
    match = Decision(
        record_ids=list(review.record_ids),
        disposition=decision.disposition,
        lifecycle=decision.lifecycle,
        auto_resolved=False,
        review_required=True,
        groups=[],
    )
    reading = review_proposal(
        sources["bank_statement"],
        sources["ledger"],
        sources["invoice"],
        match,
        proposal,
        None,
        require_verifier=False,
        consumed=consumed,
    )
    failed = set(reading.assessment.failed)
    if failed & _HARD or reading.assessment.verdict in {"FAIL", "INVALID_PROPOSAL"}:
        raise AppError(code="integrity_rejected", message="The integrity check rejected this approval.", status_code=422)
    if not reading.eligible and not failed.issubset(_SOFT):
        raise AppError(code="integrity_rejected", message="The integrity check rejected this approval.", status_code=422)
    if not reading.allocations:
        raise AppError(code="integrity_rejected", message="The integrity check rejected this approval.", status_code=422)
    for allocation in reading.allocations:
        session.add(
            FinancialAllocation(
                decision_id=decision.id,
                run_id=run.id,
                workspace_id=run.workspace_id,
                record_id=allocation.record_id,
                invoice_id=allocation.invoice_id,
                amount_cents=allocation.amount_cents,
                authorization_source="human",
            )
        )
    decision.human_authorized = True
    decision.auto_resolved = False
    decision.review_required = False
    decision.authorization_source = "human"
    decision.lifecycle = "resolved"
    decision.disposition = "matched"
    decision.outstanding_cents = max(0, int(reading.assessment.outstanding_cents))
    decision.discrepancy_cents = max(0, int(reading.assessment.discrepancy_cents))
    decision.groups = [
        {
            "allocations": [
                {"amount_cents": item.amount_cents, "invoice_id": item.invoice_id, "record_id": item.record_id}
                for item in reading.allocations
            ],
            "record_ids": list(review.record_ids),
        }
    ]
    decision.explanation = "Authorized by a human reviewer. This is an internal reconciliation decision, not a payment or an AI verification."
    review.outstanding_cents = decision.outstanding_cents
    review.discrepancy_cents = decision.discrepancy_cents
    review.integrity_verdict = reading.assessment.verdict
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="human_authorization",
        resource_type="financial_allocation",
        actor_type="user",
        actor_id=str(user_id),
        run_id=run.id,
        resource_id=str(decision.id),
        correlation_id=run.correlation_id,
        metadata={"comment_present": True, "policy_version": "integrity-v1"},
    )
