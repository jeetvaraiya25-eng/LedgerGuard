"""Dataset, file, and summary operations scoped to the verified workspace owner."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.finance import (
    AuditEvent,
    FinancialAllocation,
    FinancialDataset,
    FinancialRecord,
    ReconciliationDecision,
    ReconciliationRun,
    ReviewRequest,
    SourceFile,
)
from app.currency import DEFAULT_CURRENCY, SUPPORTED_SET
from app.database.models import Workspace
from app.exceptions import AppError
from app.config import get_settings
from app.limits import charge
from app.finance.amounts import reporting_amounts
from app.finance.audit import add_audit
from app.finance.errors import flush
from app.finance.ingest import IngestError, content_sha256, parse_upload
from app.finance.sample import demo_records, labeled_records, preset_records
from app.integrity.schema import POLICY_VERSION
from app.resilience.checkpoint import dataset_fingerprint

PAGE_MAX = 100


def workspace_for(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID) -> Workspace:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None or workspace.owner_id != user_id:
        raise AppError(code="not_found", message="Workspace was not found.", status_code=404)
    return workspace


def dataset_for(session: Session, user_id: uuid.UUID, dataset_id: uuid.UUID) -> FinancialDataset:
    dataset = session.get(FinancialDataset, dataset_id)
    if dataset is None:
        raise AppError(code="not_found", message="Dataset was not found.", status_code=404)
    workspace_for(session, user_id, dataset.workspace_id)
    return dataset


def create_dataset(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID, name: str) -> dict[str, Any]:
    workspace = workspace_for(session, user_id, workspace_id)
    dataset = FinancialDataset(
        workspace_id=workspace_id,
        owner_id=user_id,
        name=name,
        origin="upload",
        currency=workspace.currency or DEFAULT_CURRENCY,
        fingerprint="",
        record_count=0,
    )
    session.add(dataset)
    flush(session)
    add_audit(
        session,
        workspace_id=workspace_id,
        event_type="dataset_created",
        resource_type="dataset",
        actor_type="user",
        actor_id=str(user_id),
        resource_id=str(dataset.id),
    )
    flush(session)
    return _dataset(dataset)


def list_datasets(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    workspace_for(session, user_id, workspace_id)
    query = select(FinancialDataset).where(FinancialDataset.workspace_id == workspace_id).order_by(FinancialDataset.created_at.desc())
    return _page(session, query, page, page_size, _dataset)


def get_dataset(session: Session, user_id: uuid.UUID, dataset_id: uuid.UUID) -> dict[str, Any]:
    return _dataset(dataset_for(session, user_id, dataset_id))


def _record_budget(session, user_id, count):
    charge(session, f"records:{user_id}", get_settings().records_per_day,
           "Daily record limit reached. Try a smaller dataset or return tomorrow.", count)


def add_file(
    session: Session,
    user_id: uuid.UUID,
    dataset_id: uuid.UUID,
    filename: str,
    content: bytes,
    source_type: str,
) -> dict[str, Any]:
    dataset = dataset_for(session, user_id, dataset_id)
    session.refresh(dataset, with_for_update=True)
    limits = get_settings()
    if session.scalar(select(ReconciliationRun.id).where(
            ReconciliationRun.dataset_id == dataset_id, ReconciliationRun.status.in_(("PROCESSING", "QUEUED"))).limit(1)):
        raise AppError(code="conflict", status_code=409, message="Wait for the current reconciliation to finish before uploading.")
    files, size = session.execute(select(func.count(), func.coalesce(func.sum(SourceFile.byte_size), 0))
                                  .where(SourceFile.dataset_id == dataset_id)).one()
    if files >= limits.files_per_dataset or size + len(content) > limits.bytes_per_dataset:
        raise AppError(code="validation_error", message="Dataset file count or size limit reached.", status_code=413)
    if dataset.origin != "upload":
        raise AppError(code="validation_error", message="Sample datasets do not accept uploads.", status_code=422)
    try:
        records = parse_upload(filename, content, source_type, dataset.currency)
    except IngestError as exc:
        add_audit(
            session,
            workspace_id=dataset.workspace_id,
            event_type="validation_failed",
            resource_type="source_file",
            actor_type="user",
            actor_id=str(user_id),
            resource_id=str(dataset.id),
            metadata={"source_type": source_type, "error_count": len(exc.errors)},
        )
        session.commit()
        raise AppError(
            code="validation_error",
            message="The file was rejected.",
            status_code=422,
            detail={"errors": exc.errors[:100]},
        ) from None
    if dataset.record_count + len(records) > limits.records_per_dataset:
        raise AppError(code="validation_error", message="Too many records in this dataset.", status_code=413)
    _record_budget(session, user_id, len(records))
    if session.scalar(select(SourceFile.id).where(SourceFile.dataset_id == dataset_id,
                                                SourceFile.source_type == source_type)):
        raise AppError(code="conflict", message="This source was already uploaded. Select a different source.", status_code=409)
    existing_ids = set(
        session.scalars(select(FinancialRecord.record_id).where(FinancialRecord.dataset_id == dataset.id)).all()
    )
    collisions = [row["record_id"] for row in records if row["record_id"] in existing_ids]
    if collisions:
        raise AppError(
            code="validation_error",
            message="The file repeats a record id already stored in this dataset.",
            status_code=422,
            detail={"errors": [{"row": 0, "field": "record_id", "message": "Record id is already stored."}]},
        )
    source = SourceFile(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        source_type=source_type,
        filename=filename,
        content_sha256=content_sha256(content),
        byte_size=len(content),
        row_count=len(records),
    )
    session.add(source)
    for row in records:
        session.add(_record(dataset, row))
    flush(session)
    _refresh_fingerprint(session, dataset)
    add_audit(
        session,
        workspace_id=dataset.workspace_id,
        event_type="file_ingested",
        resource_type="source_file",
        actor_type="user",
        actor_id=str(user_id),
        resource_id=str(source.id),
        metadata={"source_type": source_type, "row_count": len(records), "filename": filename},
    )
    flush(session)
    return {"dataset": _dataset(dataset), "file": _file(source)}


def list_records(session: Session, user_id: uuid.UUID, dataset_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    dataset = dataset_for(session, user_id, dataset_id)
    query = (
        select(FinancialRecord)
        .where(FinancialRecord.dataset_id == dataset.id, FinancialRecord.workspace_id == dataset.workspace_id)
        .order_by(FinancialRecord.record_id)
    )
    return _page(session, query, page, page_size, _record_dict)


def create_sample(
    session: Session,
    user_id: uuid.UUID,
    workspace_id: uuid.UUID,
    name: str,
    preset: str | None,
    seed: int,
) -> dict[str, Any]:
    workspace = workspace_for(session, user_id, workspace_id)
    try:
        records = demo_records(workspace.currency) if preset is None else labeled_records(preset_records(preset, seed)[0], workspace.currency)
    except ValueError:
        raise AppError(code="validation_error", message="Preset must be small or medium.", status_code=422) from None
    except Exception:
        raise AppError(code="validation_error", message="The sample dataset could not be built.", status_code=422) from None
    if len(records) > get_settings().records_per_dataset:
        raise AppError(code="validation_error", message="Too many records in this dataset.", status_code=413)
    _record_budget(session, user_id, len(records))
    dataset = FinancialDataset(
        workspace_id=workspace_id,
        owner_id=user_id,
        name=name,
        origin="sample",
        currency=workspace.currency or DEFAULT_CURRENCY,
        fingerprint="",
        record_count=0,
    )
    session.add(dataset)
    flush(session)
    for row in records:
        session.add(_record(dataset, row))
    flush(session)
    _refresh_fingerprint(session, dataset)
    add_audit(
        session,
        workspace_id=workspace_id,
        event_type="dataset_created",
        resource_type="dataset",
        actor_type="user",
        actor_id=str(user_id),
        resource_id=str(dataset.id),
        metadata={"origin": "sample", "preset": preset or "demo", "record_count": dataset.record_count},
    )
    flush(session)
    return _dataset(dataset)


_COMPLETED_STATUSES = frozenset({"COMPLETED", "COMPLETED_WITH_REVIEW"})


def current_completed_runs(runs: list[ReconciliationRun]) -> dict[uuid.UUID, ReconciliationRun]:
    """Latest completed run for each dataset. Failed, cancelled, and in-progress runs do not replace it."""
    current: dict[uuid.UUID, ReconciliationRun] = {}
    ordered = sorted(runs, key=lambda run: (run.completed_at or run.created_at, run.created_at, str(run.id)))
    for run in ordered:
        if run.status in _COMPLETED_STATUSES:
            current[run.dataset_id] = run
    return current


def lock_dataset_row(session: Session, dataset_id: uuid.UUID) -> FinancialDataset:
    dataset = session.get(FinancialDataset, dataset_id)
    if dataset is None:
        raise AppError(code="not_found", message="Dataset was not found.", status_code=404)
    session.refresh(dataset, with_for_update=True)
    return dataset


def latest_completed_run_for_dataset(session: Session, dataset_id: uuid.UUID) -> ReconciliationRun | None:
    runs = session.scalars(select(ReconciliationRun).where(ReconciliationRun.dataset_id == dataset_id)).all()
    return current_completed_runs(list(runs)).get(dataset_id)


def review_lifecycle(run: ReconciliationRun, latest: ReconciliationRun | None, status: str) -> dict[str, Any]:
    superseded = latest is None or latest.id != run.id
    actionable = (not superseded) and status == "OPEN" and run.status in _COMPLETED_STATUSES
    reason = None
    if superseded:
        reason = (
            "This review belongs to an earlier reconciliation run. A later completed run is now current, "
            "so this review is preserved for inspection and cannot authorize a settlement."
        )
    return {"actionable": actionable, "superseded": superseded, "superseded_reason": reason}


def unmatched_record_count(
    source_ids: set[tuple[uuid.UUID, str]],
    allocated: set[tuple[uuid.UUID, str]],
) -> int:
    """Count unmatched rows per dataset. The same record id in two datasets is two rows."""
    return len(source_ids - allocated)


def summary(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID) -> dict[str, Any]:
    """Workspace totals. Current balances use the latest completed run of each dataset."""
    workspace = workspace_for(session, user_id, workspace_id)
    datasets = session.scalar(select(func.count()).select_from(FinancialDataset).where(FinancialDataset.workspace_id == workspace_id)) or 0
    runs = session.scalar(select(func.count()).select_from(ReconciliationRun).where(ReconciliationRun.workspace_id == workspace_id)) or 0
    record_count = session.scalar(select(func.count()).select_from(FinancialRecord).where(FinancialRecord.workspace_id == workspace_id)) or 0
    decisions = session.scalars(select(ReconciliationDecision).where(ReconciliationDecision.workspace_id == workspace_id)).all()
    record_rows = session.scalars(select(FinancialRecord).where(FinancialRecord.workspace_id == workspace_id)).all()
    run_rows = session.scalars(select(ReconciliationRun).where(ReconciliationRun.workspace_id == workspace_id)).all()
    runs_by_id = {row.id: row for row in run_rows}
    current_by_dataset = current_completed_runs(list(run_rows))
    current_ids = {run.id for run in current_by_dataset.values()}
    current_decisions = [item for item in decisions if item.run_id in current_ids]
    records_by_dataset: dict[uuid.UUID, dict[str, dict[str, Any]]] = {}
    for row in record_rows:
        records_by_dataset.setdefault(row.dataset_id, {})[row.record_id] = _record_dict(row)
    allocated: set[tuple[uuid.UUID, str]] = set()
    invoice_ids = {(row.dataset_id, row.record_id) for row in record_rows if row.source_type == "invoice"}
    authorized_seen: set[tuple[str, str, str]] = set()
    authorized_allocation = 0
    for allocation in session.scalars(select(FinancialAllocation).where(FinancialAllocation.workspace_id == workspace_id)).all():
        run = runs_by_id.get(allocation.run_id)
        if run is None or run.id not in current_ids:
            continue
        allocated.add((run.dataset_id, allocation.record_id))
        if (run.dataset_id, allocation.record_id) not in invoice_ids:
            continue
        key = (str(allocation.decision_id), allocation.record_id, allocation.invoice_id)
        if key in authorized_seen:
            continue
        authorized_seen.add(key)
        authorized_allocation += int(allocation.amount_cents)
    source_ids = {(row.dataset_id, row.record_id) for row in record_rows}
    current_currencies = {
        row.currency
        for row in record_rows
        if row.dataset_id in current_by_dataset
    }
    workspace_currency = workspace.currency or DEFAULT_CURRENCY
    single = next(iter(current_currencies), workspace_currency) if len(current_currencies) <= 1 else None
    amounts_available = (
        len(current_currencies) <= 1
        and (not current_currencies or (single in SUPPORTED_SET and single == workspace_currency))
    )
    currency = single if amounts_available else ("MIXED" if len(current_currencies) > 1 else next(iter(current_currencies), workspace_currency))
    exposure = 0
    exposure_unknown = 0
    observed_shortfall = 0
    observed_unknown = 0
    outstanding_unknown = 0
    unreconciled_datasets = {row.dataset_id for row in record_rows} - set(current_by_dataset)
    for item in current_decisions:
        run = runs_by_id.get(item.run_id)
        records = records_by_dataset.get(run.dataset_id, {}) if run is not None else {}
        reported = reporting_amounts(item, records)
        authorized = bool(item.auto_resolved or item.human_authorized)
        if not reported["outstanding_known"]:
            outstanding_unknown += 1
        if not amounts_available or reported["currency"] not in {None, workspace_currency}:
            if not authorized:
                exposure_unknown += 1
            if reported["observed_shortfall_cents"] is None and not authorized:
                observed_unknown += 1
            continue
        if reported["unresolved_exposure_known"] and reported["unresolved_exposure_cents"] is not None:
            exposure += int(reported["unresolved_exposure_cents"])
        elif not authorized:
            exposure_unknown += 1
        if reported["observed_shortfall_cents"] is None:
            if not authorized:
                observed_unknown += 1
        else:
            observed_shortfall += int(reported["observed_shortfall_cents"])
    automatic = sum(1 for item in current_decisions if item.authorization_source == "automatic")
    human = sum(1 for item in current_decisions if item.human_authorized)
    open_reviews = session.scalars(
        select(ReviewRequest).where(ReviewRequest.workspace_id == workspace_id, ReviewRequest.status == "OPEN")
    ).all()
    pending = sum(1 for item in open_reviews if item.run_id in current_ids)
    historical_open = sum(1 for item in open_reviews if item.run_id not in current_ids)
    outstanding_known = amounts_available and outstanding_unknown == 0 and not unreconciled_datasets
    latest = session.scalar(
        select(ReconciliationRun).where(ReconciliationRun.workspace_id == workspace_id).order_by(ReconciliationRun.created_at.desc()).limit(1)
    )
    usage = session.execute(
        select(
            func.coalesce(func.sum(ReconciliationRun.model_calls_reserved), 0),
            func.coalesce(func.sum(ReconciliationRun.model_calls_completed), 0),
            func.coalesce(func.sum(ReconciliationRun.input_tokens), 0),
            func.coalesce(func.sum(ReconciliationRun.output_tokens), 0),
            func.coalesce(func.sum(ReconciliationRun.recovery_count), 0),
        ).where(ReconciliationRun.workspace_id == workspace_id)
    ).one()
    recent = session.scalars(
        select(AuditEvent).where(AuditEvent.workspace_id == workspace_id).order_by(AuditEvent.created_at.desc()).limit(10)
    ).all()
    money = (lambda value: int(value) if amounts_available else None)
    return {
        "workspace_id": str(workspace_id),
        "dataset_count": int(datasets),
        "run_count": int(runs),
        "record_count": int(record_count),
        "current_run_count": len(current_ids),
        "authorized_automatic": automatic,
        "human_authorized": human,
        "authorized_allocation_cents": money(authorized_allocation),
        "pending_reviews": int(pending),
        "historical_open_reviews": int(historical_open),
        "outstanding_cents": money(sum(item.outstanding_cents for item in current_decisions)),
        "outstanding_known": outstanding_known,
        "outstanding_unknown_decisions": outstanding_unknown,
        "discrepancy_cents": money(sum(item.discrepancy_cents for item in current_decisions)),
        "discrepancy_count": sum(1 for item in current_decisions if item.discrepancy_cents > 0),
        "observed_shortfall_cents": money(observed_shortfall),
        "observed_shortfall_unknown": observed_unknown,
        "unresolved_exposure_cents": money(exposure),
        "unresolved_exposure_unknown": exposure_unknown,
        "amounts_available": amounts_available,
        "currency": currency,
        "duplicate_exceptions": sum(1 for item in current_decisions if item.duplicate_record_ids),
        "unmatched_records": unmatched_record_count(source_ids, allocated),
        "processing_mode": latest.processing_mode if latest is not None else None,
        "model_usage": {
            "reserved": int(usage[0]),
            "completed": int(usage[1]),
            "input_tokens": int(usage[2]),
            "output_tokens": int(usage[3]),
            "cost_known": False,
        },
        "recovery_events": int(usage[4]),
        "recent_activity": [_audit(item) for item in recent],
        "aggregate_notes": {
            "balance_scope": "Current financial balances use the latest completed run of each dataset. Repeated runs of the same dataset are not added together. Independent datasets are added. Failed, cancelled, and in-progress runs do not replace a completed run. Run count, model usage, and audit history stay workspace-wide.",
            "authorized_allocation_cents": "Invoice cents authorized on the current completed run of each dataset, counted once. Bank and ledger rows that describe the same settlement are not added again. Repeated runs of the same dataset are not added together.",
            "outstanding_cents": "Sum of confirmed outstanding_cents on current-run decisions. An unresolved case does not invent an outstanding balance. Confirmed outstanding of zero does not mean every obligation is settled when unresolved cases remain. Bank, ledger, and invoice amounts are not added together.",
            "discrepancy_cents": "Sum of stored discrepancy_cents on current-run decisions. Historical stored values stay on their original runs. Observed shortfall is reported separately when source rows can be counted. Outstanding and discrepancy are not added together.",
            "observed_shortfall_cents": "Sum of observed settlement differences derived from current-run source rows. This is not a rewrite of a historical stored discrepancy.",
            "unresolved_exposure_cents": "Sum of unresolved financial exposure on current-run decisions, counted once per case. Duplicate copies and unchosen ambiguous candidates are not added. This amount is not a confirmed loss and is not added to outstanding or discrepancy. Unknown exposure is excluded from the total.",
            "unmatched_records": "Source rows with no authorized allocation on the current completed run of their own dataset. The same record id in two datasets is counted twice.",
            "pending_reviews": "Open reviews on the current completed run of each dataset. Open reviews on earlier runs stay in the review queue and in historical_open_reviews.",
        },
    }


def list_audit(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID, page: int, page_size: int) -> dict[str, Any]:
    workspace_for(session, user_id, workspace_id)
    query = select(AuditEvent).where(AuditEvent.workspace_id == workspace_id).order_by(AuditEvent.created_at.desc())
    return _page(session, query, page, page_size, _audit)


def _refresh_fingerprint(session: Session, dataset: FinancialDataset) -> None:
    rows = session.scalars(
        select(FinancialRecord).where(FinancialRecord.dataset_id == dataset.id).order_by(FinancialRecord.record_id)
    ).all()
    grouped = {"bank_statement": [], "ledger": [], "invoice": []}
    for row in rows:
        grouped[row.source_type].append(_record_dict(row))
    dataset.fingerprint = dataset_fingerprint(grouped["bank_statement"], grouped["ledger"], grouped["invoice"])
    dataset.record_count = len(rows)


def _record(dataset: FinancialDataset, row: dict[str, Any]) -> FinancialRecord:
    return FinancialRecord(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        record_id=row["record_id"],
        source_type=row["source_type"],
        amount_cents=row["amount_cents"],
        currency=row["currency"],
        booked_on=date.fromisoformat(row["booked_on"]),
        counterparty=row["counterparty"],
        reference=row["reference"],
        description=row["description"],
        direction=row["direction"],
        account_id=row.get("account_id"),
        raw_row_hash=row["raw_row_hash"],
    )


def _dataset(dataset: FinancialDataset) -> dict[str, Any]:
    return {
        "id": str(dataset.id),
        "workspace_id": str(dataset.workspace_id),
        "name": dataset.name,
        "origin": dataset.origin,
        "fingerprint": dataset.fingerprint,
        "record_count": dataset.record_count,
        "currency": dataset.currency,
        "policy_version": POLICY_VERSION,
        "created_at": _iso(dataset.created_at),
    }


def _file(source: SourceFile) -> dict[str, Any]:
    return {
        "id": str(source.id),
        "dataset_id": str(source.dataset_id),
        "source_type": source.source_type,
        "filename": source.filename,
        "content_sha256": source.content_sha256,
        "byte_size": source.byte_size,
        "row_count": source.row_count,
    }


def _record_dict(row: FinancialRecord) -> dict[str, Any]:
    return {
        "account_id": row.account_id,
        "amount_cents": row.amount_cents,
        "booked_on": row.booked_on.isoformat(),
        "counterparty": row.counterparty,
        "currency": row.currency,
        "description": row.description,
        "direction": row.direction,
        "record_id": row.record_id,
        "reference": row.reference,
        "source_type": row.source_type,
        "raw_row_hash": row.raw_row_hash,
    }


def _audit(event: AuditEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "workspace_id": str(event.workspace_id),
        "run_id": str(event.run_id) if event.run_id else None,
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "event_type": event.event_type,
        "resource_type": event.resource_type,
        "resource_id": event.resource_id,
        "metadata": event.metadata_json,
        "correlation_id": str(event.correlation_id) if event.correlation_id else None,
        "created_at": _iso(event.created_at),
    }


def _page(session: Session, query, page: int, page_size: int, mapper) -> dict[str, Any]:
    page = 1 if page < 1 else page
    page_size = PAGE_MAX if page_size > PAGE_MAX else page_size
    page_size = 1 if page_size < 1 else page_size
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [mapper(row) for row in rows], "page": page, "page_size": page_size, "total": int(total)}


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()
