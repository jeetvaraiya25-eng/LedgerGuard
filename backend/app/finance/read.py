"""Read models for decisions, reviews, and execution events."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.finance import (
    ExecutionEvent,
    IntegrityVerification,
    Investigation,
    ReconciliationDecision,
    ReviewRequest,
)
from app.exceptions import AppError
from app.finance.datasets import _page, workspace_for
from app.finance.runs import get_run


def list_decisions(session: Session, user_id: uuid.UUID, run_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    query = select(ReconciliationDecision).where(ReconciliationDecision.run_id == run.id).order_by(ReconciliationDecision.created_at)
    return _page(session, query, page, page_size, _decision)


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
    query = select(ReviewRequest).where(ReviewRequest.run_id == run.id)
    if status:
        query = query.where(ReviewRequest.status == status)
    query = query.order_by(ReviewRequest.created_at.desc())
    return _page(session, query, page, page_size, _review)


def list_workspace_reviews(
    session: Session,
    user_id: uuid.UUID,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    status: str | None,
    sort: str,
) -> dict[str, Any]:
    workspace_for(session, user_id, workspace_id)
    query = select(ReviewRequest).where(ReviewRequest.workspace_id == workspace_id)
    if status:
        query = query.where(ReviewRequest.status == status)
    column = ReviewRequest.created_at if sort != "reason_code" else ReviewRequest.reason_code
    query = query.order_by(column.desc() if sort != "created_at_asc" else column.asc())
    return _page(session, query, page, page_size, _review)


def get_review(session: Session, user_id: uuid.UUID, review_id: uuid.UUID) -> dict[str, Any]:
    review = session.get(ReviewRequest, review_id)
    if review is None:
        raise AppError(code="not_found", message="Review was not found.", status_code=404)
    workspace_for(session, user_id, review.workspace_id)
    return _review(review)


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


def _decision(row: ReconciliationDecision) -> dict[str, Any]:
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
        "discrepancy_cents": row.discrepancy_cents,
        "exception_type": row.exception_type,
        "rule_id": row.rule_id,
        "explanation": row.explanation,
        "groups": row.groups,
        "candidate_record_ids": row.candidate_record_ids,
        "duplicate_record_ids": row.duplicate_record_ids,
        "unmatched_record_ids": row.unmatched_record_ids,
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


def _review(row: ReviewRequest) -> dict[str, Any]:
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
        "outstanding_cents": row.outstanding_cents,
        "discrepancy_cents": row.discrepancy_cents,
        "verifier_verdict": row.verifier_verdict,
        "integrity_verdict": row.integrity_verdict,
        "evidence": row.evidence,
        "created_at": row.created_at.isoformat(),
    }


def _event(row: ExecutionEvent) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "sequence": row.sequence,
        "run_id": str(row.run_id),
        "event_type": row.event_type,
        "payload": row.payload,
        "created_at": row.created_at.isoformat(),
    }
