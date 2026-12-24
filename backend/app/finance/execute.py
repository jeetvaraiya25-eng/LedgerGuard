"""Run one claimed job. Database transactions are not held across model calls."""

import logging
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.finance.attempts import ReservingProvider
from app.finance.checkpoints import PostgresCheckpointStore, latest_checkpoint
from app.finance.jobs import Claim
from app.finance.persist import load_sources, mark_failed, persist_result
from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelResponse, ModelUsage
from app.orchestrator.machine import run_investigation
from app.resilience.checkpoint import CheckpointError, dataset_fingerprint, revalidate_grants, validate_checkpoint
from app.resilience.session import RunSession

logger = logging.getLogger(__name__)


class ControlledProvider:
    """A local provider used when live model calls are not enabled."""

    def complete(self, request: Any) -> ModelResponse:
        if request.schema.__name__ == "VerifierTurn":
            payload = {"verdict": "INSUFFICIENT_EVIDENCE"}
        else:
            payload = {"action": "finish", "next_action": "human_review"}
        return ModelResponse(
            parsed=request.schema.model_validate(payload).model_dump(),
            model=request.model,
            duration_ms=0.0,
            finish_reason="stop",
            usage=ModelUsage(),
        )


def execute_claimed(
    session_factory: Callable[[], Session],
    claim: Claim,
    provider: Any | None = None,
    interrupt_stage: str | None = None,
    *,
    settings: Settings | None = None,
) -> str:
    session = session_factory()
    try:
        from app.database.finance import ReconciliationRun

        run = session.get(ReconciliationRun, claim.run_id)
        if run is None or run.workspace_id != claim.workspace_id:
            return "missing"
        sources = load_sources(session, run.dataset_id, run.workspace_id)
        fingerprint = dataset_fingerprint(sources["bank_statement"], sources["ledger"], sources["invoice"])
        if fingerprint != run.fingerprint:
            mark_failed(session, claim, "fingerprint_mismatch")
            return "fingerprint_mismatch"
        checkpoint = latest_checkpoint(session, run.id)
        session.commit()
    finally:
        session.close()
    if checkpoint is not None:
        try:
            validate_checkpoint(checkpoint, fingerprint)
            revalidate_grants(checkpoint, sources["bank_statement"], sources["ledger"], sources["invoice"])
        except CheckpointError:
            failed = session_factory()
            try:
                mark_failed(failed, claim, "authorization_rejected")
            finally:
                failed.close()
            return "authorization_rejected"
    store = PostgresCheckpointStore(
        session_factory,
        run_id=claim.run_id,
        workspace_id=claim.workspace_id,
        job_id=claim.job_id,
        fence=claim.fence,
        worker_id=claim.worker_id,
    )
    run_session = RunSession(
        store=store,
        run_id=str(claim.run_id),
        max_model_calls=claim.model_calls_limit,
        interrupt_stage=interrupt_stage,
        checkpoint_version=int(checkpoint.get("version") or 0) if checkpoint else 0,
    )
    active = provider if provider is not None else ControlledProvider()
    wrapped = ReservingProvider(active, session_factory, claim.run_id, claim.model_calls_limit) if claim.model_calls_limit else None
    models = {} if settings is None else {
        "investigator_model": settings.gemini_model,
        "verifier_model": settings.gemini_verifier_model,
    }
    try:
        result = run_investigation(
            sources["bank_statement"],
            sources["ledger"],
            sources["invoice"],
            provider=wrapped,
            session=run_session,
            resume=checkpoint,
            run_id=str(claim.run_id),
            **models,
        )
    except ProviderError as exc:
        failed = session_factory()
        try:
            mark_failed(failed, claim, exc.category)
        finally:
            failed.close()
        return exc.category
    except Exception as exc:
        logger.warning("Reconciliation worker failed type=%s", type(exc).__name__)
        failed = session_factory()
        try:
            mark_failed(failed, claim, "worker_error")
        finally:
            failed.close()
        return "worker_error"
    if result.interrupted:
        return "interrupted"
    saving = session_factory()
    try:
        return persist_result(saving, claim, result, sources)
    finally:
        saving.close()


def session_factory_for(engine) -> Callable[[], Session]:
    def factory() -> Session:
        return Session(engine)

    return factory


def parse_run_id(value: str) -> uuid.UUID:
    return uuid.UUID(value)
