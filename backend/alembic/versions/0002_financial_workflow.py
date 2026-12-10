"""Financial datasets, runs, review, and append-only audit.

Revision ID: 0002_financial_workflow
Revises: 0001_profiles_workspaces
Create Date: 2026-12-10

This revision adds tables. It does not alter auth.users, user_profiles, or
workspaces. Downgrade removes only the tables and functions added here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_financial_workflow"
down_revision: str | None = "0001_profiles_workspaces"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "financial_datasets",
    "source_files",
    "financial_records",
    "reconciliation_runs",
    "reconciliation_jobs",
    "reconciliation_decisions",
    "financial_allocations",
    "investigations",
    "integrity_verifications",
    "review_requests",
    "review_decisions",
    "audit_events",
    "execution_events",
    "run_checkpoints",
    "model_attempts",
)

_FUNCTIONS = """
CREATE OR REPLACE FUNCTION ledgerguard_dataset_owner()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    ws_owner uuid;
BEGIN
    SELECT owner_id INTO ws_owner FROM workspaces WHERE id = NEW.workspace_id;
    IF ws_owner IS NULL OR ws_owner IS DISTINCT FROM NEW.owner_id THEN
        RAISE EXCEPTION 'workspace_owner' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_reject_token()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'append_only' USING ERRCODE = 'P0001';
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_source_immutable()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'source_immutable' USING ERRCODE = 'P0001';
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_allocation_immutable()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'allocation_immutable' USING ERRCODE = 'P0001';
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_allocation_limit()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    dataset uuid;
    source_amount bigint;
    used bigint;
BEGIN
    SELECT dataset_id INTO dataset
    FROM reconciliation_runs
    WHERE id = NEW.run_id AND workspace_id = NEW.workspace_id;
    PERFORM 1
    FROM financial_records
    WHERE dataset_id = dataset
      AND workspace_id = NEW.workspace_id
      AND record_id = NEW.record_id
    FOR UPDATE;
    SELECT amount_cents INTO source_amount
    FROM financial_records
    WHERE dataset_id = dataset
      AND workspace_id = NEW.workspace_id
      AND record_id = NEW.record_id;
    IF source_amount IS NULL THEN
        RAISE EXCEPTION 'unknown_record' USING ERRCODE = 'P0001';
    END IF;
    SELECT COALESCE(SUM(amount_cents), 0) INTO used
    FROM financial_allocations
    WHERE run_id = NEW.run_id AND record_id = NEW.record_id;
    IF used + NEW.amount_cents > source_amount THEN
        RAISE EXCEPTION 'over_allocation' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_checkpoint_version()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM run_checkpoints
        WHERE run_id = NEW.run_id AND version >= NEW.version
    ) THEN
        RAISE EXCEPTION 'stale_checkpoint' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION ledgerguard_attempt_status()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'attempt_immutable' USING ERRCODE = 'P0001';
    END IF;
    IF NEW.attempt_key IS DISTINCT FROM OLD.attempt_key
       OR NEW.run_id IS DISTINCT FROM OLD.run_id
       OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
       OR OLD.status <> 'RESERVED'
       OR NEW.status NOT IN ('COMPLETED', 'FAILED') THEN
        RAISE EXCEPTION 'attempt_immutable' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$;
"""


def _protect(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {table}_select_own ON {table}
        FOR SELECT TO authenticated
        USING (
            workspace_id IN (
                SELECT id FROM workspaces WHERE owner_id = auth.uid()
            )
        )
        """
    )
    op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
    op.execute(f"REVOKE ALL ON TABLE {table} FROM anon")
    op.execute(f"REVOKE ALL ON TABLE {table} FROM authenticated")
    op.execute(f"REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE {table} FROM service_role")
    op.execute(f"GRANT SELECT ON TABLE {table} TO authenticated")


def upgrade() -> None:
    op.execute(_FUNCTIONS)
    op.create_table(
        "financial_datasets",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("origin", sa.String(length=16), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), server_default="", nullable=False),
        sa.Column("record_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE", name="financial_datasets_workspace_fkey"),
        sa.ForeignKeyConstraint(["owner_id"], ["user_profiles.id"], ondelete="RESTRICT", name="financial_datasets_owner_fkey"),
        sa.PrimaryKeyConstraint("id", name="financial_datasets_pkey"),
        sa.UniqueConstraint("id", "workspace_id", name="financial_datasets_id_workspace_unique"),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="financial_datasets_name_not_blank"),
        sa.CheckConstraint("origin IN ('upload', 'sample')", name="financial_datasets_origin"),
        sa.CheckConstraint("record_count >= 0", name="financial_datasets_record_count"),
    )
    op.create_index("financial_datasets_workspace_idx", "financial_datasets", ["workspace_id"])
    op.create_table(
        "source_files",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=128), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="source_files_dataset_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="source_files_pkey"),
        sa.UniqueConstraint("dataset_id", "source_type", name="source_files_dataset_source_unique"),
        sa.CheckConstraint("source_type IN ('bank_statement', 'ledger', 'invoice')", name="source_files_source_type"),
        sa.CheckConstraint("byte_size > 0 AND byte_size <= 1000000", name="source_files_byte_size"),
        sa.CheckConstraint("row_count > 0 AND row_count <= 5000", name="source_files_row_count"),
    )
    op.create_index("source_files_workspace_idx", "source_files", ["workspace_id"])
    op.create_table(
        "financial_records",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.String(length=80), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("booked_on", sa.Date(), nullable=False),
        sa.Column("counterparty", sa.String(length=200), nullable=False),
        sa.Column("reference", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("direction", sa.String(length=8), nullable=False),
        sa.Column("account_id", sa.String(length=80), nullable=True),
        sa.Column("raw_row_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="financial_records_dataset_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="financial_records_pkey"),
        sa.UniqueConstraint("dataset_id", "record_id", name="financial_records_dataset_record_unique"),
        sa.CheckConstraint("source_type IN ('bank_statement', 'ledger', 'invoice')", name="financial_records_source_type"),
        sa.CheckConstraint("amount_cents > 0", name="financial_records_amount"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="financial_records_currency"),
        sa.CheckConstraint("direction IN ('debit', 'credit')", name="financial_records_direction"),
        sa.CheckConstraint("char_length(record_id) > 0", name="financial_records_record_id"),
    )
    op.create_index("financial_records_workspace_idx", "financial_records", ["workspace_id"])
    op.create_index("financial_records_dataset_idx", "financial_records", ["dataset_id"])
    op.create_table(
        "reconciliation_runs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("initiated_by", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="QUEUED", nullable=False),
        sa.Column("processing_mode", sa.String(length=32), server_default="NORMAL", nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("matching_policy", sa.String(length=64), server_default="cash-v1", nullable=False),
        sa.Column("progress_done", sa.Integer(), server_default="0", nullable=False),
        sa.Column("progress_total", sa.Integer(), server_default="0", nullable=False),
        sa.Column("model_calls_reserved", sa.Integer(), server_default="0", nullable=False),
        sa.Column("model_calls_completed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("model_calls_limit", sa.Integer(), server_default="8", nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cost_known", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("error_category", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("event_seq", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("recovery_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id", "workspace_id"],
            ["financial_datasets.id", "financial_datasets.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_runs_dataset_fkey",
        ),
        sa.ForeignKeyConstraint(["initiated_by"], ["user_profiles.id"], ondelete="RESTRICT", name="reconciliation_runs_initiator_fkey"),
        sa.PrimaryKeyConstraint("id", name="reconciliation_runs_pkey"),
        sa.UniqueConstraint("id", "workspace_id", name="reconciliation_runs_id_workspace_unique"),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'COMPLETED_WITH_REVIEW', 'CANCELLED', 'FAILED')",
            name="reconciliation_runs_status",
        ),
        sa.CheckConstraint(
            "processing_mode IN ('NORMAL', 'FALLBACK_MODEL', 'SECONDARY_PROVIDER', 'DETERMINISTIC_ONLY')",
            name="reconciliation_runs_mode",
        ),
        sa.CheckConstraint("model_calls_limit >= 0 AND model_calls_reserved >= 0", name="reconciliation_runs_budget"),
        sa.CheckConstraint("model_calls_reserved <= model_calls_limit", name="reconciliation_runs_budget_cap"),
    )
    op.create_index("reconciliation_runs_workspace_idx", "reconciliation_runs", ["workspace_id", "created_at"])
    op.create_index("reconciliation_runs_status_idx", "reconciliation_runs", ["status"])
    op.create_table(
        "reconciliation_jobs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="QUEUED", nullable=False),
        sa.Column("worker_id", sa.String(length=80), nullable=True),
        sa.Column("fence", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_jobs_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="reconciliation_jobs_pkey"),
        sa.UniqueConstraint("run_id", name="reconciliation_jobs_run_unique"),
        sa.CheckConstraint("status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED')", name="reconciliation_jobs_status"),
        sa.CheckConstraint("fence >= 0 AND attempts >= 0", name="reconciliation_jobs_fence"),
    )
    op.create_index("reconciliation_jobs_claim_idx", "reconciliation_jobs", ["status", "lease_until"])
    op.create_table(
        "reconciliation_decisions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("record_ids", postgresql.JSONB(), nullable=False),
        sa.Column("disposition", sa.String(length=64), nullable=False),
        sa.Column("lifecycle", sa.String(length=64), nullable=False),
        sa.Column("auto_resolved", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("review_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("human_authorized", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("authorization_source", sa.String(length=16), server_default="none", nullable=False),
        sa.Column("outstanding_cents", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("discrepancy_cents", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("exception_type", sa.String(length=64), nullable=True),
        sa.Column("rule_id", sa.String(length=80), server_default="", nullable=False),
        sa.Column("explanation", sa.Text(), server_default="", nullable=False),
        sa.Column("groups", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("candidate_record_ids", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("duplicate_record_ids", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("unmatched_record_ids", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("investigation", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="reconciliation_decisions_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="reconciliation_decisions_pkey"),
        sa.UniqueConstraint("id", "workspace_id", name="reconciliation_decisions_id_workspace_unique"),
        sa.CheckConstraint("outstanding_cents >= 0 AND discrepancy_cents >= 0", name="reconciliation_decisions_amounts"),
        sa.CheckConstraint("authorization_source IN ('automatic', 'human', 'none')", name="reconciliation_decisions_source"),
    )
    op.create_index("reconciliation_decisions_run_idx", "reconciliation_decisions", ["run_id"])
    op.create_table(
        "financial_allocations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("decision_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.String(length=80), nullable=False),
        sa.Column("invoice_id", sa.String(length=80), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("authorization_source", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="financial_allocations_run_fkey",
        ),
        sa.ForeignKeyConstraint(
            ["decision_id", "workspace_id"],
            ["reconciliation_decisions.id", "reconciliation_decisions.workspace_id"],
            ondelete="CASCADE",
            name="financial_allocations_decision_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="financial_allocations_pkey"),
        sa.UniqueConstraint("run_id", "record_id", "invoice_id", name="financial_allocations_line_unique"),
        sa.CheckConstraint("amount_cents > 0", name="financial_allocations_amount"),
        sa.CheckConstraint("authorization_source IN ('automatic', 'human')", name="financial_allocations_source"),
    )
    op.create_index("financial_allocations_run_idx", "financial_allocations", ["run_id"])
    op.create_table(
        "investigations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("investigation_id", sa.String(length=200), nullable=False),
        sa.Column("outcome", sa.String(length=64), nullable=False),
        sa.Column("verifier_verdict", sa.String(length=64), nullable=True),
        sa.Column("summary", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="investigations_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="investigations_pkey"),
    )
    op.create_index("investigations_run_idx", "investigations", ["run_id"])
    op.create_table(
        "integrity_verifications",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.String(length=200), nullable=False),
        sa.Column("verdict", sa.String(length=32), nullable=False),
        sa.Column("eligible", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("failed_checks", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("record_ids", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="integrity_verifications_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="integrity_verifications_pkey"),
    )
    op.create_index("integrity_verifications_run_idx", "integrity_verifications", ["run_id"])
    op.create_table(
        "review_requests",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("decision_id", sa.Uuid(), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="OPEN", nullable=False),
        sa.Column("record_ids", postgresql.JSONB(), nullable=False),
        sa.Column("candidate_record_ids", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("outstanding_cents", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("discrepancy_cents", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("verifier_verdict", sa.String(length=64), nullable=True),
        sa.Column("integrity_verdict", sa.String(length=64), nullable=True),
        sa.Column("evidence", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="review_requests_run_fkey",
        ),
        sa.ForeignKeyConstraint(
            ["decision_id", "workspace_id"],
            ["reconciliation_decisions.id", "reconciliation_decisions.workspace_id"],
            ondelete="CASCADE",
            name="review_requests_decision_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="review_requests_pkey"),
        sa.UniqueConstraint("id", "workspace_id", name="review_requests_id_workspace_unique"),
        sa.CheckConstraint(
            "status IN ('OPEN', 'APPROVED', 'REJECTED', 'NEEDS_INVESTIGATION', 'UNRESOLVED')",
            name="review_requests_status",
        ),
    )
    op.create_index("review_requests_workspace_status_idx", "review_requests", ["workspace_id", "status", "created_at"])
    op.create_table(
        "review_decisions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["review_id", "workspace_id"],
            ["review_requests.id", "review_requests.workspace_id"],
            ondelete="CASCADE",
            name="review_decisions_review_fkey",
        ),
        sa.ForeignKeyConstraint(["reviewer_id"], ["user_profiles.id"], ondelete="RESTRICT", name="review_decisions_reviewer_fkey"),
        sa.PrimaryKeyConstraint("id", name="review_decisions_pkey"),
        sa.UniqueConstraint("review_id", name="review_decisions_review_unique"),
        sa.CheckConstraint("action IN ('approve', 'reject', 'needs_investigation', 'unresolved')", name="review_decisions_action"),
        sa.CheckConstraint("char_length(btrim(comment)) >= 12", name="review_decisions_comment"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=True),
        sa.Column("actor_type", sa.String(length=16), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=80), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("correlation_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE", name="audit_events_workspace_fkey"),
        sa.PrimaryKeyConstraint("id", name="audit_events_pkey"),
    )
    op.create_index("audit_events_workspace_idx", "audit_events", ["workspace_id", "created_at"])
    op.create_index("audit_events_run_idx", "audit_events", ["run_id"])
    op.create_table(
        "execution_events",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="execution_events_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="execution_events_pkey"),
        sa.UniqueConstraint("run_id", "sequence", name="execution_events_sequence_unique"),
    )
    op.create_index("execution_events_run_seq_idx", "execution_events", ["run_id", "sequence"])
    op.create_table(
        "run_checkpoints",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("checkpoint_id", sa.String(length=200), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="run_checkpoints_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="run_checkpoints_pkey"),
        sa.UniqueConstraint("run_id", "version", name="run_checkpoints_version_unique"),
        sa.CheckConstraint("version > 0", name="run_checkpoints_version"),
    )
    op.create_table(
        "model_attempts",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_key", sa.String(length=200), nullable=False),
        sa.Column("agent", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error_category", sa.String(length=64), nullable=True),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reserved_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["run_id", "workspace_id"],
            ["reconciliation_runs.id", "reconciliation_runs.workspace_id"],
            ondelete="CASCADE",
            name="model_attempts_run_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="model_attempts_pkey"),
        sa.UniqueConstraint("run_id", "attempt_key", name="model_attempts_key_unique"),
        sa.CheckConstraint("status IN ('RESERVED', 'COMPLETED', 'FAILED')", name="model_attempts_status"),
    )
    op.create_index("model_attempts_run_idx", "model_attempts", ["run_id"])
    op.execute(
        """
        CREATE TRIGGER financial_datasets_owner
        BEFORE INSERT OR UPDATE ON financial_datasets
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_dataset_owner();

        CREATE TRIGGER reconciliation_runs_set_updated_at
        BEFORE UPDATE ON reconciliation_runs
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_set_updated_at();

        CREATE TRIGGER reconciliation_jobs_set_updated_at
        BEFORE UPDATE ON reconciliation_jobs
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_set_updated_at();

        CREATE TRIGGER financial_records_immutable
        BEFORE UPDATE OR DELETE ON financial_records
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_source_immutable();

        CREATE TRIGGER financial_allocations_immutable
        BEFORE UPDATE OR DELETE ON financial_allocations
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_allocation_immutable();

        CREATE TRIGGER financial_allocations_limit
        BEFORE INSERT ON financial_allocations
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_allocation_limit();

        CREATE TRIGGER audit_events_append_only
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_reject_token();

        CREATE TRIGGER run_checkpoints_append_only
        BEFORE UPDATE OR DELETE ON run_checkpoints
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_reject_token();

        CREATE TRIGGER run_checkpoints_version
        BEFORE INSERT ON run_checkpoints
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_checkpoint_version();

        CREATE TRIGGER model_attempts_status
        BEFORE UPDATE OR DELETE ON model_attempts
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_attempt_status();
        """
    )
    for table in _TABLES:
        _protect(table)


def downgrade() -> None:
    for table in reversed(_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_select_own ON {table}")
    op.drop_table("model_attempts")
    op.drop_table("run_checkpoints")
    op.drop_table("execution_events")
    op.drop_table("audit_events")
    op.drop_table("review_decisions")
    op.drop_table("review_requests")
    op.drop_table("integrity_verifications")
    op.drop_table("investigations")
    op.drop_table("financial_allocations")
    op.drop_table("reconciliation_decisions")
    op.drop_table("reconciliation_jobs")
    op.drop_table("reconciliation_runs")
    op.drop_table("financial_records")
    op.drop_table("source_files")
    op.drop_table("financial_datasets")
    op.execute(
        """
        DROP FUNCTION IF EXISTS ledgerguard_attempt_status();
        DROP FUNCTION IF EXISTS ledgerguard_checkpoint_version();
        DROP FUNCTION IF EXISTS ledgerguard_allocation_limit();
        DROP FUNCTION IF EXISTS ledgerguard_allocation_immutable();
        DROP FUNCTION IF EXISTS ledgerguard_source_immutable();
        DROP FUNCTION IF EXISTS ledgerguard_reject_token();
        DROP FUNCTION IF EXISTS ledgerguard_dataset_owner();
        """
    )
