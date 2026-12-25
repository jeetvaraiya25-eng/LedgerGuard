"""Workspace-scoped financial tables.

Amounts are integer cents. Source rows are immutable after insert. Audit rows
and allocations reject updates and deletes in the database. Those triggers do
not stop a privileged database administrator.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.currency import currency_check_sql
from app.database.base import Base


def _timestamp() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


class FinancialDataset(Base):
    """One uploaded or synthetic collection inside a workspace."""

    __tablename__ = "financial_datasets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="CASCADE", name="financial_datasets_workspace_fkey"
        ),
        UniqueConstraint("id", "workspace_id", name="financial_datasets_id_workspace_unique"),
        CheckConstraint("char_length(btrim(name)) > 0", name="financial_datasets_name_not_blank"),
        CheckConstraint("origin IN ('upload', 'sample')", name="financial_datasets_origin"),
        CheckConstraint("record_count >= 0", name="financial_datasets_record_count"),
        CheckConstraint(currency_check_sql("currency"), name="financial_datasets_currency"),
        Index("financial_datasets_workspace_idx", "workspace_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    origin: Mapped[str] = mapped_column(String(16), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="USD")
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, server_default="")
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = _timestamp()


class SourceFile(Base):
    """Provenance for one accepted upload. The file bytes are not stored."""

    __tablename__ = "source_files"
    __table_args__ = (
        UniqueConstraint("dataset_id", "source_type", name="source_files_dataset_source_unique"),
        ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="source_files_dataset_fkey",
        ),
        CheckConstraint(
            "source_type IN ('bank_statement', 'ledger', 'invoice')",
            name="source_files_source_type",
        ),
        CheckConstraint("byte_size > 0 AND byte_size <= 1000000", name="source_files_byte_size"),
        CheckConstraint("row_count > 0 AND row_count <= 5000", name="source_files_row_count"),
        Index("source_files_workspace_idx", "workspace_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    dataset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(128), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class FinancialRecord(Base):
    """Immutable source row. Amounts stay in integer cents."""

    __tablename__ = "financial_records"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_id", name="financial_records_dataset_record_unique"),
        ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="financial_records_dataset_fkey",
        ),
        CheckConstraint(
            "source_type IN ('bank_statement', 'ledger', 'invoice')",
            name="financial_records_source_type",
        ),
        CheckConstraint("amount_cents > 0", name="financial_records_amount"),
        CheckConstraint(currency_check_sql("currency"), name="financial_records_currency"),
        CheckConstraint("direction IN ('debit', 'credit')", name="financial_records_direction"),
        CheckConstraint("char_length(record_id) > 0", name="financial_records_record_id"),
        Index("financial_records_workspace_idx", "workspace_id"),
        Index("financial_records_dataset_idx", "dataset_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    dataset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    record_id: Mapped[str] = mapped_column(String(80), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    booked_on: Mapped[date] = mapped_column(Date, nullable=False)
    counterparty: Mapped[str] = mapped_column(String(200), nullable=False)
    reference: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    account_id: Mapped[str | None] = mapped_column(String(80))
    raw_row_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class ReconciliationRun(Base):
    """One reconciliation request. Lifecycle is separate from the financial outcome."""

    __tablename__ = "reconciliation_runs"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="reconciliation_runs_id_workspace_unique"),
        ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_runs_dataset_fkey",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'COMPLETED_WITH_REVIEW', 'CANCELLED', 'FAILED')",
            name="reconciliation_runs_status",
        ),
        CheckConstraint(
            "processing_mode IN ('NORMAL', 'FALLBACK_MODEL', 'SECONDARY_PROVIDER', 'DETERMINISTIC_ONLY')",
            name="reconciliation_runs_mode",
        ),
        CheckConstraint("model_calls_limit >= 0 AND model_calls_reserved >= 0", name="reconciliation_runs_budget"),
        CheckConstraint("model_calls_reserved <= model_calls_limit", name="reconciliation_runs_budget_cap"),
        Index("reconciliation_runs_workspace_idx", "workspace_id", "created_at"),
        Index("reconciliation_runs_status_idx", "status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    dataset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    initiated_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="QUEUED")
    processing_mode: Mapped[str] = mapped_column(String(32), nullable=False, server_default="NORMAL")
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    matching_policy: Mapped[str] = mapped_column(String(64), nullable=False, server_default="cash-v1")
    progress_done: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    progress_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    model_calls_reserved: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    model_calls_completed: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    model_calls_limit: Mapped[int] = mapped_column(Integer, nullable=False, server_default="8")
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_known: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    error_category: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    event_seq: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    recovery_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _timestamp()
    updated_at: Mapped[datetime] = _timestamp()


class ReconciliationJob(Base):
    """One queue row per run. The fence rejects a worker that lost its lease."""

    __tablename__ = "reconciliation_jobs"
    __table_args__ = (
        UniqueConstraint("run_id", name="reconciliation_jobs_run_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_jobs_run_fkey",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED')",
            name="reconciliation_jobs_status",
        ),
        CheckConstraint("fence >= 0 AND attempts >= 0", name="reconciliation_jobs_fence"),
        Index("reconciliation_jobs_claim_idx", "status", "lease_until"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="QUEUED")
    worker_id: Mapped[str | None] = mapped_column(String(80))
    fence: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _timestamp()
    updated_at: Mapped[datetime] = _timestamp()


class ReconciliationDecision(Base):
    """A persisted matcher or review outcome. Automatic authorization is explicit."""

    __tablename__ = "reconciliation_decisions"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="reconciliation_decisions_id_workspace_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_decisions_run_fkey",
        ),
        CheckConstraint("outstanding_cents >= 0 AND discrepancy_cents >= 0", name="reconciliation_decisions_amounts"),
        CheckConstraint(
            "authorization_source IN ('automatic', 'human', 'none')",
            name="reconciliation_decisions_source",
        ),
        Index("reconciliation_decisions_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    record_ids: Mapped[list] = mapped_column(JSONB, nullable=False)
    disposition: Mapped[str] = mapped_column(String(64), nullable=False)
    lifecycle: Mapped[str] = mapped_column(String(64), nullable=False)
    auto_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    human_authorized: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    authorization_source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="none")
    outstanding_cents: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    discrepancy_cents: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    exception_type: Mapped[str | None] = mapped_column(String(64))
    rule_id: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    groups: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    candidate_record_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    duplicate_record_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    unmatched_record_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    investigation: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _timestamp()


class FinancialAllocation(Base):
    """An authorized allocation. Rows are insert-only."""

    __tablename__ = "financial_allocations"
    __table_args__ = (
        UniqueConstraint("run_id", "record_id", "invoice_id", name="financial_allocations_line_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="financial_allocations_run_fkey",
        ),
        ForeignKeyConstraint(
            ["decision_id", "workspace_id"],
            ["reconciliation_decisions.id", "reconciliation_decisions.workspace_id"],
            ondelete="CASCADE",
            name="financial_allocations_decision_fkey",
        ),
        CheckConstraint("amount_cents > 0", name="financial_allocations_amount"),
        CheckConstraint(
            "authorization_source IN ('automatic', 'human')",
            name="financial_allocations_source",
        ),
        Index("financial_allocations_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    decision_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    record_id: Mapped[str] = mapped_column(String(80), nullable=False)
    invoice_id: Mapped[str] = mapped_column(String(80), nullable=False)
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    authorization_source: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class Investigation(Base):
    """One stored investigation summary. Hidden model reasoning is not stored."""

    __tablename__ = "investigations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="investigations_run_fkey",
        ),
        Index("investigations_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    investigation_id: Mapped[str] = mapped_column(String(200), nullable=False)
    outcome: Mapped[str] = mapped_column(String(64), nullable=False)
    verifier_verdict: Mapped[str | None] = mapped_column(String(64))
    summary: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = _timestamp()


class IntegrityVerification(Base):
    """One integrity reading. A passing proposal is not stored as authorized by itself."""

    __tablename__ = "integrity_verifications"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="integrity_verifications_run_fkey",
        ),
        Index("integrity_verifications_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    proposal_id: Mapped[str] = mapped_column(String(200), nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    failed_checks: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    record_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = _timestamp()


class ReviewRequest(Base):
    """A case a person must settle. Approval cannot bypass hard financial checks."""

    __tablename__ = "review_requests"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="review_requests_id_workspace_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="review_requests_run_fkey",
        ),
        ForeignKeyConstraint(
            ["decision_id", "workspace_id"],
            ["reconciliation_decisions.id", "reconciliation_decisions.workspace_id"],
            ondelete="CASCADE",
            name="review_requests_decision_fkey",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'APPROVED', 'REJECTED', 'NEEDS_INVESTIGATION', 'UNRESOLVED')",
            name="review_requests_status",
        ),
        Index("review_requests_workspace_status_idx", "workspace_id", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    decision_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="OPEN")
    record_ids: Mapped[list] = mapped_column(JSONB, nullable=False)
    candidate_record_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    outstanding_cents: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    discrepancy_cents: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    verifier_verdict: Mapped[str | None] = mapped_column(String(64))
    integrity_verdict: Mapped[str | None] = mapped_column(String(64))
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = _timestamp()


class ReviewDecision(Base):
    """One human decision. A second decision for the same request is rejected."""

    __tablename__ = "review_decisions"
    __table_args__ = (
        UniqueConstraint("review_id", name="review_decisions_review_unique"),
        ForeignKeyConstraint(
            ["review_id", "workspace_id"],
            ["review_requests.id", "review_requests.workspace_id"],
            ondelete="CASCADE",
            name="review_decisions_review_fkey",
        ),
        CheckConstraint(
            "action IN ('approve', 'reject', 'needs_investigation', 'unresolved')",
            name="review_decisions_action",
        ),
        CheckConstraint("char_length(btrim(comment)) >= 12", name="review_decisions_comment"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    review_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class AuditEvent(Base):
    """Append-only application audit row."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("audit_events_workspace_idx", "workspace_id", "created_at"),
        Index("audit_events_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(80))
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(80))
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    created_at: Mapped[datetime] = _timestamp()


class ExecutionEvent(Base):
    """Ordered activity for a later dashboard stream."""

    __tablename__ = "execution_events"
    __table_args__ = (
        UniqueConstraint("run_id", "sequence", name="execution_events_sequence_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="execution_events_run_fkey",
        ),
        Index("execution_events_run_seq_idx", "run_id", "sequence"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class RunCheckpoint(Base):
    """A versioned checkpoint. A lower version cannot replace a higher one."""

    __tablename__ = "run_checkpoints"
    __table_args__ = (
        UniqueConstraint("run_id", "version", name="run_checkpoints_version_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="run_checkpoints_run_fkey",
        ),
        CheckConstraint("version > 0", name="run_checkpoints_version"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _timestamp()


class ModelAttempt(Base):
    """A budget reservation committed before an external model request."""

    __tablename__ = "model_attempts"
    __table_args__ = (
        UniqueConstraint("run_id", "attempt_key", name="model_attempts_key_unique"),
        ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="model_attempts_run_fkey",
        ),
        CheckConstraint("status IN ('RESERVED', 'COMPLETED', 'FAILED')", name="model_attempts_status"),
        Index("model_attempts_run_idx", "run_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    attempt_key: Mapped[str] = mapped_column(String(200), nullable=False)
    agent: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_category: Mapped[str | None] = mapped_column(String(64))
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reserved_at: Mapped[datetime] = _timestamp()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UsageLimit(Base):
    __tablename__ = "usage_limits"
    scope: Mapped[str] = mapped_column(String(128), primary_key=True)
    period: Mapped[int] = mapped_column(BigInteger)
    used: Mapped[int] = mapped_column(BigInteger)
