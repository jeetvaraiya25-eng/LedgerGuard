"""Run creation, listing, and cancellation. The API does not execute the reconciliation."""

import uuid
from typing import Any

from sqlalchemy import func, select, text
from app.config import get_settings
from app.limits import charge, denied
from sqlalchemy.orm import Session

from app.database.finance import ReconciliationDecision, ReconciliationJob, ReconciliationRun
from app.exceptions import AppError
from app.finance.audit import add_audit
from app.finance.datasets import dataset_for, latest_completed_run_for_dataset, workspace_for
from app.finance.errors import flush
from app.integrity.schema import POLICY_VERSION

MAX_ATTEMPTS = 3
FRESH_RUN_NOTICES = (
    "The new run is a fresh reconciliation.",
    "Previous human decisions remain preserved in historical records.",
    "Previous authorizations are not automatically carried forward.",
    "Unresolved cases may require human review again.",
    "The latest completed run becomes the current financial snapshot.",
)


def dataset_run_notice(session: Session, user_id: uuid.UUID, dataset_id: uuid.UUID) -> dict[str, Any]:
    dataset = dataset_for(session, user_id, dataset_id)
    latest = latest_completed_run_for_dataset(session, dataset.id)
    human_authorized = session.scalar(
        select(func.count())
        .select_from(ReconciliationDecision)
        .join(ReconciliationRun, ReconciliationRun.id == ReconciliationDecision.run_id)
        .where(ReconciliationRun.dataset_id == dataset.id, ReconciliationDecision.human_authorized.is_(True))
    ) or 0
    requires = int(human_authorized) > 0
    return {
        "dataset_id": str(dataset.id),
        "requires_fresh_reconciliation_confirmation": requires,
        "human_authorized_decisions": int(human_authorized),
        "latest_completed_run_id": str(latest.id) if latest is not None else None,
        "notices": list(FRESH_RUN_NOTICES) if requires else [],
    }


def create_run(
    session: Session,
    user_id: uuid.UUID,
    dataset_id: uuid.UUID,
    model_call_limit: int,
    request_id: uuid.UUID | None = None,
    confirm_fresh_reconciliation: bool = False,
) -> dict[str, Any]:
    dataset = dataset_for(session, user_id, dataset_id)
    session.refresh(dataset, with_for_update=True)
    settings = get_settings()
    if dataset.record_count < 1 or not dataset.fingerprint:
        raise AppError(code="validation_error", message="The dataset has no financial records.", status_code=422)
    if model_call_limit < 0 or model_call_limit > 40:
        raise AppError(code="validation_error", message="Model call limit must be between 0 and 40.", status_code=422)
    # Serialize queue admission until this transaction commits. Claims only reduce queued work.
    session.execute(text("SELECT pg_advisory_xact_lock(3829107)"))
    active = ReconciliationRun.status.in_(("QUEUED", "PROCESSING"))
    correlation = uuid.uuid5(user_id, f"{dataset_id}:{request_id}") if request_id else uuid.uuid4()
    if request_id:
        prior = session.scalar(select(ReconciliationRun).where(
            ReconciliationRun.dataset_id == dataset_id, ReconciliationRun.correlation_id == correlation))
        if prior:
            return {**_run(prior), "reused": True}
    previous = session.scalar(select(ReconciliationRun).where(
        ReconciliationRun.dataset_id == dataset_id, active))
    if previous:
        return {**_run(previous), "reused": True}
    notice = dataset_run_notice(session, user_id, dataset_id)
    if notice["requires_fresh_reconciliation_confirmation"] and not confirm_fresh_reconciliation:
        raise AppError(
            code="conflict",
            message="This dataset has human-authorized decisions. Confirm that the new run is a fresh reconciliation before it is queued.",
            status_code=409,
        )
    if session.scalar(select(func.count()).select_from(ReconciliationRun).where(
            active, ReconciliationRun.initiated_by == user_id)) >= settings.active_per_user:
        raise denied("You already have active reconciliations. Wait for one to finish.", 30)
    if session.scalar(select(func.count()).select_from(ReconciliationJob).where(
            ReconciliationJob.status == "QUEUED")) >= settings.queue_capacity:
        raise denied("The reconciliation queue is full. Please try again shortly.", 30)
    charge(session, f"runs:{user_id}", settings.runs_per_day, "Daily reconciliation limit reached.")
    model_call_limit = min(model_call_limit, settings.max_model_calls)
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
        correlation_id=correlation,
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
    from app.workers.wake import request_wake

    request_wake()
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
