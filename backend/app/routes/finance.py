"""Authenticated financial routes. Identity comes from the verified token subject."""

import json
from collections.abc import Generator
from pathlib import Path
from uuid import UUID

from fastapi import Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.routing import APIRouter
from sqlalchemy.orm import Session

from app.database.connection import DatabaseUnavailable, get_db_session
from app.exceptions import AppError
from app.finance.audit import add_audit
from app.finance.datasets import (
    add_file,
    create_dataset,
    create_sample,
    get_dataset,
    list_audit,
    list_datasets,
    list_records,
    summary,
    workspace_for,
)
from app.finance.ingest import MAX_BYTES
from app.finance.read import (
    get_review,
    list_decisions,
    list_events,
    list_integrity,
    list_investigations,
    list_run_reviews,
    list_workspace_reviews,
)
from app.finance.review_flow import decide_review
from app.finance.runs import cancel_run, create_run, dataset_run_notice, list_runs, run_payload
from app.finance.stream import iter_events
from app.schemas.finance import ChaosExperimentBody, DatasetCreate, JsonRecords, ReviewActionBody, RunCreate, SampleCreate
from app.security.dependencies import get_current_user_id

router = APIRouter(tags=["finance"])
_SAMPLES = Path(__file__).resolve().parents[2] / "samples"
_SAMPLE_FILES = {
    "bank_statement.csv": "text/csv",
    "ledger.csv": "text/csv",
    "invoice.csv": "text/csv",
    "bank_statement.json": "application/json",
}


def get_finance_session(request: Request) -> Generator[Session, None, None]:
    generator = get_db_session(request.app.state.settings)
    try:
        session = next(generator)
    except DatabaseUnavailable:
        raise AppError(code="database_unavailable", message="The database is unavailable.", status_code=503) from None
    try:
        yield session
    except Exception as exc:
        from app.workers.wake import clear_wake

        clear_wake()
        try:
            generator.throw(exc)
        except StopIteration:
            return
        raise
    else:
        try:
            next(generator)
        except StopIteration:
            from app.workers.wake import flush_wake

            flush_wake()
            return
        from app.workers.wake import flush_wake

        flush_wake()


@router.get("/samples/{filename}")
def download_sample(filename: str) -> Response:
    media = _SAMPLE_FILES.get(filename)
    path = _SAMPLES / filename
    if media is None or not path.is_file():
        raise AppError(code="not_found", message="Sample file was not found.", status_code=404)
    return Response(content=path.read_bytes(), media_type=media)


@router.post("/workspaces/{workspace_id}/datasets")
def post_dataset(
    workspace_id: UUID,
    body: DatasetCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return create_dataset(session, user_id, workspace_id, body.name.strip())


@router.get("/workspaces/{workspace_id}/datasets")
def get_datasets(
    workspace_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_datasets(session, user_id, workspace_id, page, page_size)


@router.post("/workspaces/{workspace_id}/datasets/sample")
def post_sample(
    workspace_id: UUID,
    body: SampleCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return create_sample(session, user_id, workspace_id, body.name.strip(), body.preset, body.seed)


@router.get("/datasets/{dataset_id}")
def get_one_dataset(
    dataset_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return get_dataset(session, user_id, dataset_id)


@router.post("/datasets/{dataset_id}/files")
async def post_file(
    dataset_id: UUID,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            payload = JsonRecords.model_validate_json(await request.body())
        except ValueError:
            raise AppError(code="validation_error", message="Invalid JSON records.", status_code=422) from None
        encoded = json.dumps({"source_type": payload.source_type, "records": payload.records}).encode("utf-8")
        return add_file(session, user_id, dataset_id, payload.filename, encoded, payload.source_type)
    async with request.form(max_files=1, max_fields=1, max_part_size=1024) as form:
        upload = form.get("file")
        source_type = form.get("source_type")
        if upload is None or not hasattr(upload, "read") or not isinstance(source_type, str):
            raise AppError(code="validation_error", message="Upload a file and a source type.", status_code=422)
        content = await upload.read(MAX_BYTES + 1)
        return add_file(session, user_id, dataset_id, str(upload.filename or ""), content, source_type)


@router.get("/datasets/{dataset_id}/records")
def get_records(
    dataset_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_records(session, user_id, dataset_id, page, page_size)


@router.get("/datasets/{dataset_id}/run-notice")
def get_run_notice(
    dataset_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return dataset_run_notice(session, user_id, dataset_id)


@router.post("/datasets/{dataset_id}/runs")
def post_run(
    dataset_id: UUID,
    body: RunCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return create_run(
        session,
        user_id,
        dataset_id,
        body.model_call_limit,
        body.request_id,
        body.confirm_fresh_reconciliation,
    )


@router.get("/workspaces/{workspace_id}/runs")
def get_runs(
    workspace_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_runs(session, user_id, workspace_id, page, page_size)


@router.get("/runs/{run_id}")
def get_one_run(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return run_payload(session, user_id, run_id)


@router.post("/runs/{run_id}/cancel")
def post_cancel(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return cancel_run(session, user_id, run_id)


@router.get("/runs/{run_id}/decisions")
def get_decisions(
    run_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_decisions(session, user_id, run_id, page, page_size)


@router.get("/runs/{run_id}/investigations")
def get_investigations(
    run_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_investigations(session, user_id, run_id, page, page_size)


@router.get("/runs/{run_id}/integrity")
def get_integrity(
    run_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_integrity(session, user_id, run_id, page, page_size)


@router.get("/runs/{run_id}/reviews")
def get_run_reviews(
    run_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    status: str | None = None,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_run_reviews(session, user_id, run_id, page, page_size, status)


@router.get("/runs/{run_id}/events")
def get_events(
    run_id: UUID,
    after: int = Query(default=0, ge=0),
    page_size: int = Query(default=100, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_events(session, user_id, run_id, after, page_size)


@router.get("/runs/{run_id}/events/stream")
def get_event_stream(
    run_id: UUID,
    request: Request,
    after: int = Query(default=0, ge=0),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> StreamingResponse:
    from app.finance.runs import get_run

    get_run(session, user_id, run_id)
    header = request.headers.get("last-event-id")
    cursor = after
    if header and header.isdigit():
        cursor = max(cursor, int(header))
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        from app.database.connection import create_db_engine
        from app.finance.execute import session_factory_for

        factory = session_factory_for(create_db_engine(request.app.state.settings))
    return StreamingResponse(
        iter_events(factory, user_id, run_id, cursor, idle_seconds=2.0),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/workspaces/{workspace_id}/reviews")
def get_workspace_reviews(
    workspace_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    status: str | None = None,
    sort: str = Query(default="created_at"),
    scope: str = Query(default="current"),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_workspace_reviews(session, user_id, workspace_id, page, page_size, status, sort, scope)


@router.get("/reviews/{review_id}")
def get_one_review(
    review_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return get_review(session, user_id, review_id)


@router.post("/reviews/{review_id}/decision")
def post_review_decision(
    review_id: UUID,
    body: ReviewActionBody,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    proposal = None
    if body.allocation_record_ids is not None:
        proposal = {
            "allocation_record_ids": body.allocation_record_ids,
            "allocation_invoice_ids": body.allocation_invoice_ids or [],
            "allocation_amounts": body.allocation_amounts or [],
        }
    return decide_review(session, user_id, review_id, body.action, body.comment, proposal)


@router.get("/workspaces/{workspace_id}/audit")
def get_audit(
    workspace_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return list_audit(session, user_id, workspace_id, page, page_size)


@router.get("/workspaces/{workspace_id}/summary")
def get_summary(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    return summary(session, user_id, workspace_id)


@router.post("/workspaces/{workspace_id}/chaos/experiments")
def post_chaos(
    workspace_id: UUID,
    body: ChaosExperimentBody,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    session: Session = Depends(get_finance_session),
) -> dict:
    if not request.app.state.settings.chaos_experiments_enabled:
        raise AppError(code="not_found", message="Chaos experiments are not enabled.", status_code=404)
    workspace_for(session, user_id, workspace_id)
    import sys

    root = Path(__file__).resolve().parents[3]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from eval.chaos.runner import SCENARIOS, run_scenario

    if body.scenario not in SCENARIOS:
        raise AppError(code="validation_error", message="Scenario is not an approved synthetic experiment.", status_code=422)
    dataset = Path(__file__).resolve().parents[3] / "eval" / "fixtures" / "ai_value"
    result = run_scenario(body.scenario, dataset, body.seed)
    public = {
        "scenario": result.get("scenario"),
        "status": result.get("status"),
        "elapsed_ms": result.get("elapsed_ms"),
        "fake_provider": True,
        "simulated": True,
        "live_provider": False,
        "wrongful_auto": result.get("wrongful_auto"),
        "integrity_violations": result.get("integrity_violations"),
        "unaccounted": result.get("unaccounted"),
        "processing_mode": result.get("mode") or result.get("processing_mode"),
    }
    add_audit(
        session,
        workspace_id=workspace_id,
        event_type="chaos_experiment_simulated",
        resource_type="chaos_experiment",
        actor_type="user",
        actor_id=str(user_id),
        metadata={"scenario": body.scenario, "simulated": True, "live_provider": False},
    )
    return public
