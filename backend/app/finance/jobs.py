"""PostgreSQL job queue. Two workers cannot hold the same active fence."""

import uuid
from dataclasses import dataclass

from datetime import datetime, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.database.finance import ExecutionEvent, ReconciliationJob, ReconciliationRun
from app.finance.audit import add_audit
from app.finance.errors import flush
from app.finance.runs import MAX_ATTEMPTS


@dataclass(frozen=True)
class Claim:
    job_id: uuid.UUID
    run_id: uuid.UUID
    workspace_id: uuid.UUID
    fence: int
    worker_id: str
    attempts: int
    model_calls_limit: int


def recover_expired(session: Session) -> int:
    """Fail jobs that have used their attempts and lost the lease."""
    rows = session.execute(
        text(
            """
            UPDATE reconciliation_jobs AS job
            SET status = 'FAILED', updated_at = now()
            WHERE job.status = 'RUNNING'
              AND job.lease_until < now()
              AND job.attempts >= :max_attempts
            RETURNING job.run_id, job.workspace_id
            """
        ),
        {"max_attempts": MAX_ATTEMPTS},
    ).all()
    for run_id, workspace_id in rows:
        run = session.get(ReconciliationRun, run_id)
        if run is not None and run.status == "PROCESSING":
            run.status = "FAILED"
            run.error_category = "lease_expired"
            run.completed_at = datetime.now(timezone.utc)
            add_audit(
                session,
                workspace_id=workspace_id,
                event_type="run_failed",
                resource_type="reconciliation_run",
                actor_type="system",
                run_id=run_id,
                resource_id=str(run_id),
                correlation_id=run.correlation_id,
                metadata={"error_category": "lease_expired"},
            )
    flush(session)
    return len(rows)


def claim_next(session: Session, worker_id: str, lease_seconds: int = 120, run_id: uuid.UUID | None = None) -> Claim | None:
    recover_expired(session)
    row = session.execute(
        text(
            """
            UPDATE reconciliation_jobs AS job
            SET status = 'RUNNING',
                worker_id = :worker,
                fence = job.fence + 1,
                attempts = job.attempts + 1,
                lease_until = now() + make_interval(secs => :lease),
                updated_at = now()
            WHERE job.id = (
                SELECT candidate.id
                FROM reconciliation_jobs AS candidate
                JOIN reconciliation_runs AS run ON run.id = candidate.run_id
                WHERE (
                    candidate.status = 'QUEUED'
                    OR (
                        candidate.status = 'RUNNING'
                        AND candidate.lease_until < now()
                        AND candidate.attempts < :max_attempts
                    )
                )
                AND run.status IN ('QUEUED', 'PROCESSING')
                AND run.cancel_requested = false
                AND (CAST(:run_id AS uuid) IS NULL OR candidate.run_id = CAST(:run_id AS uuid))
                ORDER BY candidate.created_at
                FOR UPDATE OF candidate SKIP LOCKED
                LIMIT 1
            )
            RETURNING job.id, job.run_id, job.workspace_id, job.fence, job.attempts
            """
        ),
        {"worker": worker_id, "lease": lease_seconds, "max_attempts": MAX_ATTEMPTS, "run_id": run_id},
    ).first()
    if row is None:
        session.commit()
        return None
    run = session.get(ReconciliationRun, row.run_id)
    if run is None:
        session.rollback()
        return None
    run.status = "PROCESSING"
    if run.started_at is None:
        run.started_at = datetime.now(timezone.utc)
    if row.attempts > 1:
        run.recovery_count += 1
    run.event_seq = int(run.event_seq or 0) + 1
    session.add(
        ExecutionEvent(
            run_id=run.id,
            workspace_id=run.workspace_id,
            sequence=run.event_seq,
            event_type="worker_claimed",
            payload={"fence": int(row.fence), "attempts": int(row.attempts)},
        )
    )
    add_audit(
        session,
        workspace_id=row.workspace_id,
        event_type="worker_claimed",
        resource_type="reconciliation_job",
        actor_type="worker",
        actor_id=worker_id,
        run_id=row.run_id,
        resource_id=str(row.id),
        correlation_id=run.correlation_id,
        metadata={"fence": int(row.fence), "attempts": int(row.attempts)},
    )
    flush(session)
    limit = run.model_calls_limit
    session.commit()
    return Claim(
        job_id=row.id,
        run_id=row.run_id,
        workspace_id=row.workspace_id,
        fence=int(row.fence),
        worker_id=worker_id,
        attempts=int(row.attempts),
        model_calls_limit=limit,
    )


def heartbeat(session: Session, claim: Claim, lease_seconds: int = 120) -> bool:
    updated = session.execute(
        text(
            """
            UPDATE reconciliation_jobs
            SET lease_until = now() + make_interval(secs => :lease), updated_at = now()
            WHERE id = :job_id AND fence = :fence AND worker_id = :worker AND status = 'RUNNING'
            """
        ),
        {"lease": lease_seconds, "job_id": claim.job_id, "fence": claim.fence, "worker": claim.worker_id},
    )
    session.commit()
    return updated.rowcount == 1


def held_job(session: Session, claim: Claim) -> ReconciliationJob | None:
    return session.scalar(
        select(ReconciliationJob).where(
            ReconciliationJob.id == claim.job_id,
            ReconciliationJob.fence == claim.fence,
            ReconciliationJob.worker_id == claim.worker_id,
            ReconciliationJob.status == "RUNNING",
            ReconciliationJob.lease_until > func.now(),
        ).with_for_update()
    )
