"""Run creation, listing, and cancellation. The API does not execute the reconciliation."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.finance import ReconciliationJob, ReconciliationRun
from app.exceptions import AppError
from app.finance.audit import add_audit
from app.finance.datasets import dataset_for, workspace_for
from app.finance.errors import flush
from app.integrity.schema import POLICY_VERSION

MAX_ATTEMPTS = 3


def create_run(session: Session, user_id: uuid.UUID, dataset_id: uuid.UUID, model_call_limit: int) -> dict[str, Any]:
    dataset = dataset_for(session, user_id, dataset_id)
    if dataset.record_count < 1 or not dataset.fingerprint:
        raise AppError(code="validation_error", message="The dataset has no financial records.", status_code=422)
    if model_call_limit < 0 or model_call_limit > 40:
        raise AppError(code="validation_error", message="Model call limit must be between 0 and 40.", status_code=422)
    run = ReconciliationRun(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        initiated_by=user_id,
        status="QUEUED",
        processing_mode="NORMAL",
        fingerprint=dataset.fingerprint,
        policy_version=POLICY_VERSION,
        matching_policy="cash-v1",
        progress_total=dataset.record_count,
        model_calls_limit=model_call_limit,
        correlation_id=uuid.uuid4(),
    )
    session.add(run)
    flush(session)
    session.add(ReconciliationJob(run_id=run.id, workspace_id=run.workspace_id, status="QUEUED"))
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="run_created",
        resource_type="reconciliation_run",
        actor_type="user",
        actor_id=str(user_id),
        run_id=run.id,
        resource_id=str(run.id),
        correlation_id=run.correlation_id,
        metadata={"fingerprint": run.fingerprint, "policy_version": POLICY_VERSION},
    )
    flush(session)
    return _run(run)


def list_runs(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    workspace_for(session, user_id, workspace_id)
    from app.finance.datasets import _page

    query = select(ReconciliationRun).where(ReconciliationRun.workspace_id == workspace_id).order_by(ReconciliationRun.created_at.desc())
    return _page(session, query, page, page_size, _run)


def get_run(session: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> ReconciliationRun:
    run = session.get(ReconciliationRun, run_id)
    if run is None:
        raise AppError(code="not_found", message="Run was not found.", status_code=404)
    workspace_for(session, user_id, run.workspace_id)
    return run


def run_payload(session: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> dict[str, Any]:
    return _run(get_run(session, user_id, run_id))


def cancel_run(session: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> dict[str, Any]:
    run = get_run(session, user_id, run_id)
    if run.status in {"COMPLETED", "COMPLETED_WITH_REVIEW", "CANCELLED", "FAILED"}:
        raise AppError(code="conflict", message="This run can no longer be cancelled.", status_code=409)
    job = session.scalar(select(ReconciliationJob).where(ReconciliationJob.run_id == run.id).with_for_update())
    if run.status == "QUEUED":
        run.status = "CANCELLED"
        run.completed_at = func.now()
        if job is not None and job.status == "QUEUED":
            job.status = "CANCELLED"
    else:
        run.cancel_requested = True
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="run_cancellation_requested",
        resource_type="reconciliation_run",
        actor_type="user",
        actor_id=str(user_id),
        run_id=run.id,
        resource_id=str(run.id),
        correlation_id=run.correlation_id,
    )
    flush(session)
    session.refresh(run)
    return _run(run)


def _run(run: ReconciliationRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "workspace_id": str(run.workspace_id),
        "dataset_id": str(run.dataset_id),
        "initiated_by": str(run.initiated_by),
        "status": run.status,
        "processing_mode": run.processing_mode,
        "fingerprint": run.fingerprint,
        "policy_version": run.policy_version,
        "matching_policy": run.matching_policy,
        "progress_done": run.progress_done,
        "progress_total": run.progress_total,
        "model_calls_reserved": run.model_calls_reserved,
        "model_calls_completed": run.model_calls_completed,
        "model_calls_limit": run.model_calls_limit,
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
        "cost_known": False,
        "error_category": run.error_category,
        "correlation_id": str(run.correlation_id),
        "recovery_count": run.recovery_count,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }
