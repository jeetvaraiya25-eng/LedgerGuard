"""Store the reconciliation engine's output. An AI proposal is not authorized here."""

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.finance import (
    ExecutionEvent,
    FinancialAllocation,
    FinancialDataset,
    FinancialRecord,
    IntegrityVerification,
    Investigation,
    ReconciliationDecision,
    ReconciliationJob,
    ReconciliationRun,
    ReviewRequest,
)
from app.currency import format_minor
from app.finance.amounts import reporting_amounts
from app.finance.audit import add_audit, sanitize
from app.finance.datasets import _record_dict
from app.finance.errors import flush
from app.finance.jobs import Claim, held_job
from app.integrity import gate_deterministic
from app.integrity.arithmetic import allocations_of
from app.integrity.schema import POLICY_VERSION
from app.matching.models import Decision

_REASONS = {
    "ambiguous": ("ambiguous_match", "More than one candidate fits these records."),
    "amount_discrepancy": ("amount_discrepancy", "The amounts do not agree."),
    "amount_overpayment": ("amount_overpayment", "Cash is greater than the invoice. The overage was not authorized."),
    "date_discrepancy": ("date_discrepancy", "The dates are outside the ordinary window."),
    "duplicate_record": ("duplicate_record", "A repeated source row was found."),
    "duplicate": ("duplicate_record", "A repeated source row was found."),
    "missing_bank": ("missing_bank", "Bank settlement evidence is missing. The present sources agree. This is not a confirmed financial loss."),
    "missing_ledger": ("missing_ledger", "Ledger evidence is missing. The present sources agree. This is not a confirmed financial loss."),
    "missing_invoice": ("missing_invoice", "Invoice evidence is missing. The present sources agree. This is not a confirmed financial loss."),
    "missing_counterpart": ("missing_counterpart", "No counterpart was found."),
    "partial_or_amount_discrepancy": ("unsupported_partial", "The settlement is short and was not authorized."),
    "conflicting_evidence": ("conflicting_evidence", "The evidence conflicts."),
    "provider_failure": ("provider_failure", "The model provider failed and a person needs to review this case."),
}
_MODES = {"NORMAL", "FALLBACK_MODEL", "SECONDARY_PROVIDER", "DETERMINISTIC_ONLY"}


def load_sources(session: Session, dataset_id: uuid.UUID, workspace_id: uuid.UUID) -> dict[str, list[dict[str, Any]]]:
    rows = session.scalars(
        select(FinancialRecord)
        .where(FinancialRecord.dataset_id == dataset_id, FinancialRecord.workspace_id == workspace_id)
        .order_by(FinancialRecord.record_id)
    ).all()
    grouped: dict[str, list[dict[str, Any]]] = {"bank_statement": [], "ledger": [], "invoice": []}
    for row in rows:
        grouped[row.source_type].append(_record_dict(row))
    return grouped


def persist_result(session: Session, claim: Claim, result: Any, sources: dict[str, list[dict[str, Any]]]) -> str:
    """Revalidate automatic decisions and commit them with the checkpoint fence."""
    job = held_job(session, claim)
    run = session.get(ReconciliationRun, claim.run_id)
    if job is None or run is None or run.workspace_id != claim.workspace_id:
        session.rollback()
        return "stale_worker"
    dataset = session.get(FinancialDataset, run.dataset_id)
    if dataset is not None:
        session.refresh(dataset, with_for_update=True)
    if run.cancel_requested:
        _finish(session, run, job, "CANCELLED", "cancelled")
        return "cancelled"
    gated = gate_deterministic(sources["bank_statement"], sources["ledger"], sources["invoice"], list(result.decisions))
    records = {
        row["record_id"]: row
        for rows in sources.values()
        for row in rows
    }
    seen: set[str] = set()
    review_count = 0
    for decision in gated.decisions:
        stored, opened = _store_decision(session, run, decision, gated, records)
        seen.update(decision.record_ids)
        review_count += opened
    missing = [
        row["record_id"]
        for rows in sources.values()
        for row in rows
        if row["record_id"] not in seen
    ]
    if missing:
        _store_gap(session, run, missing)
        review_count += 1
    for verdict in gated.verdicts:
        session.add(
            IntegrityVerification(
                run_id=run.id,
                workspace_id=run.workspace_id,
                proposal_id=verdict.proposal_id[:200],
                verdict=verdict.verdict,
                eligible=verdict.authorization_eligible,
                policy_version=verdict.policy_version,
                failed_checks=list(verdict.failed_checks),
                record_ids=list(verdict.record_ids),
            )
        )
    _investigations(session, run, result)
    for event in list(getattr(result, "events", [])) + list(getattr(result, "resilience_events", [])):
        payload = sanitize(event.as_dict() if hasattr(event, "as_dict") else {})
        _event(session, run, str(payload.get("event_type") or "execution"), payload)
    mode = result.processing_mode if result.processing_mode in _MODES else "NORMAL"
    run.processing_mode = mode
    if result.budget_exhausted and run.model_calls_limit:
        run.error_category = "budget_exhausted"
    run.progress_done = run.progress_total
    status = "COMPLETED_WITH_REVIEW" if review_count else "COMPLETED"
    _event(session, run, "run_completed", {"status": status, "processing_mode": mode, "reviews": review_count})
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="run_completed",
        resource_type="reconciliation_run",
        actor_type="worker",
        actor_id=claim.worker_id,
        run_id=run.id,
        resource_id=str(run.id),
        correlation_id=run.correlation_id,
        metadata={"status": status, "processing_mode": mode, "authorized": gated.authorized, "denied": gated.denied},
    )
    _finish(session, run, job, status, None)
    return status


def mark_failed(session: Session, claim: Claim, category: str) -> bool:
    job = held_job(session, claim)
    run = session.get(ReconciliationRun, claim.run_id)
    if job is None or run is None:
        session.rollback()
        return False
    run.error_category = category[:64]
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="run_failed",
        resource_type="reconciliation_run",
        actor_type="worker",
        actor_id=claim.worker_id,
        run_id=run.id,
        resource_id=str(run.id),
        correlation_id=run.correlation_id,
        metadata={"error_category": category[:64]},
    )
    _finish(session, run, job, "FAILED", category[:64])
    return True


def _store_decision(
    session: Session,
    run: ReconciliationRun,
    decision: Decision,
    gated: Any,
    records: dict[str, dict[str, Any]],
) -> tuple[ReconciliationDecision, int]:
    source = "automatic" if decision.auto_resolved else "none"
    stored = ReconciliationDecision(
        run_id=run.id,
        workspace_id=run.workspace_id,
        record_ids=list(decision.record_ids),
        disposition=decision.disposition[:64],
        lifecycle=decision.lifecycle[:64],
        auto_resolved=bool(decision.auto_resolved),
        review_required=bool(decision.review_required),
        human_authorized=False,
        authorization_source=source,
        outstanding_cents=max(0, int(decision.outstanding_cents)),
        discrepancy_cents=max(0, int(decision.discrepancy_cents)),
        exception_type=decision.exception_type,
        rule_id=(decision.rule_id or "")[:80],
        explanation=(decision.explanation or "")[:2000],
        groups=_jsonable(decision.groups),
        candidate_record_ids=list(decision.candidate_record_ids),
        duplicate_record_ids=list(decision.duplicate_record_ids),
        unmatched_record_ids=list(decision.unmatched_record_ids),
        investigation=_investigation_summary(decision.investigation),
    )
    session.add(stored)
    flush(session)
    opened = 0
    if decision.auto_resolved:
        for allocation in allocations_of(decision.groups):
            session.add(
                FinancialAllocation(
                    decision_id=stored.id,
                    run_id=run.id,
                    workspace_id=run.workspace_id,
                    record_id=allocation.record_id,
                    invoice_id=allocation.invoice_id,
                    amount_cents=allocation.amount_cents,
                    authorization_source="automatic",
                )
            )
        add_audit(
            session,
            workspace_id=run.workspace_id,
            event_type="automatic_authorization",
            resource_type="reconciliation_decision",
            actor_type="system",
            run_id=run.id,
            resource_id=str(stored.id),
            correlation_id=run.correlation_id,
            metadata={"policy_version": POLICY_VERSION, "record_ids": list(decision.record_ids)},
        )
    elif decision.review_required or decision.exception_type or decision.unmatched_record_ids or decision.duplicate_record_ids:
        _review(session, run, stored, decision, gated, records=records)
        opened = 1
        if not decision.auto_resolved and decision.rule_id:
            add_audit(
                session,
                workspace_id=run.workspace_id,
                event_type="authorization_rejected",
                resource_type="reconciliation_decision",
                actor_type="system",
                run_id=run.id,
                resource_id=str(stored.id),
                correlation_id=run.correlation_id,
                metadata={"rule_id": decision.rule_id},
            )
    flush(session)
    return stored, opened


def _store_gap(session: Session, run: ReconciliationRun, missing: list[str]) -> None:
    stored = ReconciliationDecision(
        run_id=run.id,
        workspace_id=run.workspace_id,
        record_ids=missing,
        disposition="unmatched",
        lifecycle="unresolved",
        auto_resolved=False,
        review_required=True,
        authorization_source="none",
        unmatched_record_ids=missing,
        rule_id="missing_counterpart",
        explanation="These source records were not present in a reconciliation decision.",
    )
    session.add(stored)
    flush(session)
    _review(session, run, stored, None, None, reason=("missing_counterpart", "No counterpart was found."), record_ids=missing)


def _review(session, run, stored, decision, gated, reason=None, record_ids=None, records=None) -> None:
    code, text = reason or _reason(decision, records or {})
    reported = reporting_amounts(stored if decision is None else decision, records or {})
    currency = next((row.get("currency") for row in (records or {}).values() if isinstance(row, dict) and row.get("currency")), None)
    if decision is not None and reported["missing_evidence_cents"] is not None:
        text = (
            f"{text} The missing evidence is {format_minor(reported['missing_evidence_cents'], currency)}. "
            "That amount is unresolved exposure, not a confirmed discrepancy."
        )
    elif decision is not None and reported["observed_shortfall_cents"]:
        text = (
            f"{text} The observed settlement shortfall is {format_minor(reported['observed_shortfall_cents'], currency)}. "
            "Outstanding is not confirmed because no settlement was authorized."
        )
    verdict = None
    if gated is not None and decision is not None:
        for item in gated.verdicts:
            if set(item.record_ids) == set(decision.record_ids):
                verdict = item.verdict
                break
    verifier = None
    if decision is not None and isinstance(decision.investigation, dict):
        verifier = decision.investigation.get("verdict")
    session.add(
        ReviewRequest(
            run_id=run.id,
            workspace_id=run.workspace_id,
            decision_id=stored.id,
            reason_code=code,
            explanation=text,
            status="OPEN",
            record_ids=record_ids if record_ids is not None else list(decision.record_ids),
            candidate_record_ids=list(decision.candidate_record_ids) if decision is not None else [],
            amount_cents=reported["missing_evidence_cents"] or reported["observed_shortfall_cents"] or 0,
            outstanding_cents=stored.outstanding_cents,
            discrepancy_cents=stored.discrepancy_cents,
            verifier_verdict=verifier if isinstance(verifier, str) else None,
            integrity_verdict=verdict,
            evidence={
                "rule_id": stored.rule_id,
                "exception_type": stored.exception_type,
                "outstanding_known": reported["outstanding_known"],
                "observed_shortfall_cents": reported["observed_shortfall_cents"],
                "missing_evidence_cents": reported["missing_evidence_cents"],
                "unresolved_exposure_cents": reported["unresolved_exposure_cents"],
                "unresolved_exposure_known": reported["unresolved_exposure_known"],
                "authorized_allocation_cents": reported["authorized_allocation_cents"],
            },
        )
    )
    add_audit(
        session,
        workspace_id=run.workspace_id,
        event_type="review_created",
        resource_type="review_request",
        actor_type="system",
        run_id=run.id,
        resource_id=str(stored.id),
        correlation_id=run.correlation_id,
        metadata={"reason_code": code},
    )
    _event(session, run, "review_created", {"reason_code": code, "decision_id": str(stored.id)})


def _investigations(session: Session, run: ReconciliationRun, result: Any) -> None:
    grouped: dict[str, list[Any]] = {}
    for event in getattr(result, "events", []):
        grouped.setdefault(event.investigation_id or "run", []).append(event)
    for investigation_id, events in grouped.items():
        verdicts = [event.verdict for event in events if event.verdict]
        outcomes = [event.outcome for event in events if event.outcome]
        session.add(
            Investigation(
                run_id=run.id,
                workspace_id=run.workspace_id,
                investigation_id=investigation_id[:200],
                outcome=(outcomes[-1] if outcomes else "recorded")[:64],
                verifier_verdict=verdicts[-1][:64] if verdicts else None,
                summary=sanitize({"events": [event.event_type for event in events], "model": events[-1].model}),
            )
        )


def _finish(session: Session, run: ReconciliationRun, job: ReconciliationJob, status: str, category: str | None) -> None:
    run.status = status
    run.completed_at = datetime.now(timezone.utc)
    if category:
        run.error_category = category
    job.status = "CANCELLED" if status == "CANCELLED" else "FAILED" if status == "FAILED" else "SUCCEEDED"
    flush(session)
    session.commit()


def _event(session: Session, run: ReconciliationRun, event_type: str, payload: dict[str, Any]) -> None:
    run.event_seq = int(run.event_seq or 0) + 1
    session.add(
        ExecutionEvent(
            run_id=run.id,
            workspace_id=run.workspace_id,
            sequence=run.event_seq,
            event_type=event_type[:64],
            payload=sanitize(payload) or {},
        )
    )


def _reason(decision: Decision | None, records: dict[str, dict[str, Any]] | None = None) -> tuple[str, str]:
    if decision is None:
        return ("needs_review", "A person needs to review this case.")
    key = decision.exception_type or decision.rule_id or "needs_review"
    if decision.duplicate_record_ids:
        key = "duplicate_record"
    return _REASONS.get(key, ("needs_review", "A person needs to review this case."))


def _investigation_summary(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    kept = {}
    for key in (
        "outcome",
        "verdict",
        "action",
        "tool_calls",
        "model",
        "proposal_id",
        "investigation_type",
        "hypotheses",
        "reasons",
        "detected_discrepancy_cents",
    ):
        if key in value:
            kept[key] = value[key]
    return sanitize(kept)


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, float):
        return value
    return str(value)


def count_attempts(session: Session, run_id: uuid.UUID) -> int:
    return int(session.scalar(select(func.count()).select_from(FinancialAllocation).where(FinancialAllocation.run_id == run_id)) or 0)
