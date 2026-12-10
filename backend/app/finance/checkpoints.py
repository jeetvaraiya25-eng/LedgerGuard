"""PostgreSQL checkpoints. A stored grant is rechecked before it is trusted."""

import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.finance import ReconciliationJob, RunCheckpoint
from app.resilience.checkpoint import CheckpointError, assert_clean


class PostgresCheckpointStore:
    """Commit each checkpoint in its own transaction. A stale fence cannot write."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        *,
        run_id: uuid.UUID,
        workspace_id: uuid.UUID,
        job_id: uuid.UUID,
        fence: int,
        worker_id: str,
    ) -> None:
        self.session_factory = session_factory
        self.run_id = run_id
        self.workspace_id = workspace_id
        self.job_id = job_id
        self.fence = fence
        self.worker_id = worker_id

    def save(self, checkpoint: dict[str, Any]) -> None:
        try:
            assert_clean(checkpoint)
        except CheckpointError:
            raise
        version = checkpoint.get("version")
        if type(version) is not int or version < 1:
            raise CheckpointError("schema")
        session = self.session_factory()
        try:
            job = session.scalar(
                select(ReconciliationJob).where(
                    ReconciliationJob.id == self.job_id,
                    ReconciliationJob.fence == self.fence,
                    ReconciliationJob.worker_id == self.worker_id,
                    ReconciliationJob.status == "RUNNING",
                    ReconciliationJob.lease_until > func.now(),
                )
            )
            if job is None or job.workspace_id != self.workspace_id:
                raise CheckpointError("stale_worker")
            current = session.scalar(select(func.max(RunCheckpoint.version)).where(RunCheckpoint.run_id == self.run_id)) or 0
            if version <= int(current):
                raise CheckpointError("stale_checkpoint")
            session.add(
                RunCheckpoint(
                    run_id=self.run_id,
                    workspace_id=self.workspace_id,
                    checkpoint_id=str(checkpoint.get("checkpoint_id") or f"ckpt-{self.run_id}-{version}"),
                    version=version,
                    fingerprint=str(checkpoint.get("dataset_fingerprint") or ""),
                    payload=checkpoint,
                )
            )
            session.commit()
        except CheckpointError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise CheckpointError("rejected") from None
        finally:
            session.close()

    def load(self, checkpoint_id: str) -> dict[str, Any]:
        session = self.session_factory()
        try:
            row = session.scalar(
                select(RunCheckpoint).where(
                    RunCheckpoint.checkpoint_id == checkpoint_id,
                    RunCheckpoint.run_id == self.run_id,
                    RunCheckpoint.workspace_id == self.workspace_id,
                )
            )
            if row is None:
                raise CheckpointError("missing")
            payload = dict(row.payload)
            if payload.get("dataset_fingerprint") != row.fingerprint:
                raise CheckpointError("fingerprint_mismatch")
            assert_clean(payload)
            return payload
        finally:
            session.close()


def latest_checkpoint(session: Session, run_id: uuid.UUID) -> dict[str, Any] | None:
    row = session.scalar(
        select(RunCheckpoint).where(RunCheckpoint.run_id == run_id).order_by(RunCheckpoint.version.desc()).limit(1)
    )
    if row is None:
        return None
    return dict(row.payload)
