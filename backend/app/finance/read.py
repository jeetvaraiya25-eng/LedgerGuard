"""Read models for decisions, reviews, and execution events."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.finance import (
    ExecutionEvent,
    FinancialAllocation,
    FinancialRecord,
    IntegrityVerification,
    Investigation,
    ReconciliationDecision,
    ReconciliationRun,
    ReviewDecision,
    ReviewRequest,
)
from app.exceptions import AppError
from app.finance.amounts import reporting_amounts
from app.finance.datasets import _page, _record_dict, current_completed_runs, review_lifecycle, workspace_for
from app.finance.runs import get_run


def list_decisions(session: Session, user_id: uuid.UUID, run_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    records = _records_for_run(session, run)
    allocations = _allocations_for_run(session, run)
    query = select(ReconciliationDecision).where(ReconciliationDecision.run_id == run.id).order_by(ReconciliationDecision.created_at)
    return _page(session, query, page, page_size, lambda row: _decision(row, records, allocations))


def list_investigations(session: Session, user_id: uuid.UUID, run_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    query = select(Investigation).where(Investigation.run_id == run.id).order_by(Investigation.created_at)
    return _page(session, query, page, page_size, _investigation)


def list_integrity(session: Session, user_id: uuid.UUID, run_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    query = select(IntegrityVerification).where(IntegrityVerification.run_id == run.id).order_by(IntegrityVerification.created_at)
    return _page(session, query, page, page_size, _integrity)


def list_run_reviews(
    session: Session,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    page: int,
    page_size: int,
    status: str | None,
) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    records = _records_for_run(session, run)
    latest = _latest_run(session, run.dataset_id)
    query = select(ReviewRequest).where(ReviewRequest.run_id == run.id)
    if status:
        query = query.where(ReviewRequest.status == status)
    query = query.order_by(ReviewRequest.created_at.desc())
    return _page(
        session,
        query,
        page,
        page_size,
        lambda row: _review(
            row,
            records,
            session.get(ReconciliationDecision, row.decision_id),
            run,
            latest,
            _review_decision(session, row.id),
        ),
    )


def list_workspace_reviews(
    session: Session,
    user_id: uuid.UUID,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    status: str | None,
    sort: str,
    scope: str = "current",
) -> dict[str, Any]:
    workspace_for(session, user_id, workspace_id)
    if scope not in {"current", "superseded", "all"}:
        raise AppError(code="validation_error", message="Review scope must be current, superseded, or all.", status_code=422)
    runs = session.scalars(select(ReconciliationRun).where(ReconciliationRun.workspace_id == workspace_id)).all()
    current_ids = {run.id for run in current_completed_runs(list(runs)).values()}
    runs_by_id = {run.id: run for run in runs}
    latest_by_dataset = current_completed_runs(list(runs))
    query = select(ReviewRequest).where(ReviewRequest.workspace_id == workspace_id)
    if scope == "current":
        query = query.where(ReviewRequest.run_id.in_(current_ids or {uuid.UUID(int=0)}))
    elif scope == "superseded":
        if current_ids:
            query = query.where(ReviewRequest.run_id.notin_(current_ids))
    if status:
        query = query.where(ReviewRequest.status == status)
    column = ReviewRequest.created_at if sort != "reason_code" else ReviewRequest.reason_code
    query = query.order_by(column.desc() if sort != "created_at_asc" else column.asc())
    return _page(
        session,
        query,
        page,
        page_size,
        lambda row: _review(
            row,
            _records_for_workspace_run(session, row.run_id),
            session.get(ReconciliationDecision, row.decision_id),
            runs_by_id.get(row.run_id),
            latest_by_dataset.get(runs_by_id[row.run_id].dataset_id) if row.run_id in runs_by_id else None,
            _review_decision(session, row.id),
        ),
    )


def get_review(session: Session, user_id: uuid.UUID, review_id: uuid.UUID) -> dict[str, Any]:
    review = session.get(ReviewRequest, review_id)
    if review is None:
        raise AppError(code="not_found", message="Review was not found.", status_code=404)
    workspace_for(session, user_id, review.workspace_id)
    run = session.get(ReconciliationRun, review.run_id)
    latest = _latest_run(session, run.dataset_id) if run is not None else None
    return _review(
        review,
        _records_for_workspace_run(session, review.run_id),
        session.get(ReconciliationDecision, review.decision_id),
        run,
        latest,
        _review_decision(session, review.id),
    )


def list_events(session: Session, user_id: uuid.UUID, run_id: uuid.UUID, after: int, page_size: int) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    page_size = 100 if page_size > 100 else page_size
    page_size = 1 if page_size < 1 else page_size
    rows = session.scalars(
        select(ExecutionEvent)
        .where(ExecutionEvent.run_id == run.id, ExecutionEvent.sequence > after)
        .order_by(ExecutionEvent.sequence)
        .limit(page_size)
    ).all()
    return {"items": [_event(row) for row in rows], "run_status": run.status}


def _decision(
    row: ReconciliationDecision,
    records: dict[str, dict[str, Any]] | None = None,
    allocations: dict[str, int] | None = None,
) -> dict[str, Any]:
    reported = reporting_amounts(row, records or {})
    authorized = (allocations or {}).get(str(row.id), reported["authorized_allocation_cents"])
    return {
        "id": str(row.id),
        "run_id": str(row.run_id),
        "record_ids": row.record_ids,
        "disposition": row.disposition,
        "lifecycle": row.lifecycle,
        "auto_resolved": row.auto_resolved,
        "review_required": row.review_required,
        "human_authorized": row.human_authorized,
        "authorization_source": row.authorization_source,
        "outstanding_cents": row.outstanding_cents,
        "outstanding_known": reported["outstanding_known"],
        "discrepancy_cents": row.discrepancy_cents,
        "observed_shortfall_cents": reported["observed_shortfall_cents"],
        "missing_evidence_cents": reported["missing_evidence_cents"],
        "unresolved_exposure_cents": reported["unresolved_exposure_cents"],
        "unresolved_exposure_known": reported["unresolved_exposure_known"],
        "authorized_allocation_cents": authorized if (row.auto_resolved or row.human_authorized) else 0,
        "currency": reported["currency"],
        "exception_type": row.exception_type,
        "rule_id": row.rule_id,
        "explanation": row.explanation,
        "groups": row.groups,
        "candidate_record_ids": row.candidate_record_ids,
        "duplicate_record_ids": row.duplicate_record_ids,
        "unmatched_record_ids": row.unmatched_record_ids,
        "created_at": row.created_at.isoformat(),
    }


def _investigation(row: Investigation) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "run_id": str(row.run_id),
        "investigation_id": row.investigation_id,
        "outcome": row.outcome,
        "verifier_verdict": row.verifier_verdict,
        "summary": row.summary,
        "created_at": row.created_at.isoformat(),
    }


def _integrity(row: IntegrityVerification) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "run_id": str(row.run_id),
        "proposal_id": row.proposal_id,
        "verdict": row.verdict,
        "eligible": row.eligible,
        "policy_version": row.policy_version,
        "failed_checks": row.failed_checks,
        "record_ids": row.record_ids,
        "created_at": row.created_at.isoformat(),
    }


def _latest_run(session: Session, dataset_id: uuid.UUID) -> ReconciliationRun | None:
    runs = session.scalars(select(ReconciliationRun).where(ReconciliationRun.dataset_id == dataset_id)).all()
    return current_completed_runs(list(runs)).get(dataset_id)


def _review(
    row: ReviewRequest,
    records: dict[str, dict[str, Any]] | None = None,
    decision: ReconciliationDecision | None = None,
    run: ReconciliationRun | None = None,
    latest: ReconciliationRun | None = None,
    review_decision: ReviewDecision | None = None,
) -> dict[str, Any]:
    source = decision if decision is not None else row
    reported = reporting_amounts(source, records or {})
    evidence = dict(row.evidence or {})
    evidence.update(
        {
            "outstanding_known": reported["outstanding_known"],
            "observed_shortfall_cents": reported["observed_shortfall_cents"],
            "missing_evidence_cents": reported["missing_evidence_cents"],
            "unresolved_exposure_cents": reported["unresolved_exposure_cents"],
            "unresolved_exposure_known": reported["unresolved_exposure_known"],
            "verifier_applicability": _verifier_note(row.verifier_verdict),
            "integrity_applicability": _integrity_note(row.integrity_verdict, decision),
        }
    )
    return {
        "id": str(row.id),
        "run_id": str(row.run_id),
        "workspace_id": str(row.workspace_id),
        "decision_id": str(row.decision_id),
        "reason_code": row.reason_code,
        "explanation": row.explanation,
        "status": row.status,
        "record_ids": row.record_ids,
        "candidate_record_ids": row.candidate_record_ids,
        "invoice_record_ids": [
            record_id
            for record_id in row.record_ids
            if (records or {}).get(str(record_id), {}).get("source_type") == "invoice"
        ],
        "outstanding_cents": row.outstanding_cents,
        "outstanding_known": reported["outstanding_known"],
        "discrepancy_cents": row.discrepancy_cents,
        "observed_shortfall_cents": reported["observed_shortfall_cents"],
        "missing_evidence_cents": reported["missing_evidence_cents"],
        "unresolved_exposure_cents": reported["unresolved_exposure_cents"],
        "unresolved_exposure_known": reported["unresolved_exposure_known"],
        "amount_cents": row.amount_cents,
        "currency": reported["currency"],
        "verifier_verdict": row.verifier_verdict,
        "integrity_verdict": row.integrity_verdict,
        "evidence": evidence,
        "created_at": row.created_at.isoformat(),
        "decision_comment": None if review_decision is None else review_decision.comment,
        "decision_action": None if review_decision is None else review_decision.action,
        "decided_at": None if review_decision is None else review_decision.created_at.isoformat(),
        **(review_lifecycle(run, latest, row.status) if run is not None else {"actionable": False, "superseded": True, "superseded_reason": "This review is no longer consistent."}),
    }


def _review_decision(session: Session, review_id: uuid.UUID) -> ReviewDecision | None:
    return session.scalar(select(ReviewDecision).where(ReviewDecision.review_id == review_id))


def _records_for_run(session: Session, run: ReconciliationRun) -> dict[str, dict[str, Any]]:
    rows = session.scalars(
        select(FinancialRecord).where(
            FinancialRecord.dataset_id == run.dataset_id,
            FinancialRecord.workspace_id == run.workspace_id,
        )
    ).all()
    return {row.record_id: _record_dict(row) for row in rows}


def _records_for_workspace_run(session: Session, run_id: uuid.UUID) -> dict[str, dict[str, Any]]:
    run = session.get(ReconciliationRun, run_id)
    if run is None:
        return {}
    return _records_for_run(session, run)


def _allocations_for_run(session: Session, run: ReconciliationRun) -> dict[str, int]:
    rows = session.scalars(select(FinancialAllocation).where(FinancialAllocation.run_id == run.id)).all()
    invoice_ids = {
        row.record_id
        for row in session.scalars(
            select(FinancialRecord).where(
                FinancialRecord.dataset_id == run.dataset_id,
                FinancialRecord.workspace_id == run.workspace_id,
                FinancialRecord.source_type == "invoice",
            )
        ).all()
    }
    totals: dict[str, int] = {}
    seen: set[tuple[str, str, str]] = set()
    for row in rows:
        if row.record_id not in invoice_ids:
            continue
        key = (str(row.decision_id), row.record_id, row.invoice_id)
        if key in seen:
            continue
        seen.add(key)
        totals[str(row.decision_id)] = totals.get(str(row.decision_id), 0) + int(row.amount_cents)
    return totals


def _verifier_note(verdict: str | None) -> str:
    if verdict:
        return "A verifier verdict was recorded."
    return "Verifier not required or not recorded for this case. A missing verdict is not a provider failure."


def _integrity_note(verdict: str | None, decision: ReconciliationDecision | None) -> str:
    if verdict:
        return "An integrity verdict was recorded."
    if decision is not None and not decision.auto_resolved and not decision.human_authorized:
        return "Integrity authorization is not applicable until a settlement is proposed. This case was not authorized."
    return "Integrity evidence was not recorded for this case."


def _event(row: ExecutionEvent) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "sequence": row.sequence,
        "run_id": str(row.run_id),
        "event_type": row.event_type,
        "payload": row.payload,
        "created_at": row.created_at.isoformat(),
    }
