# Database

**Status: financial tables exist.** The repository revisions run through `0005_native_currency`. The hosted database is at `0005_native_currency`. `0002_financial_workflow` adds the financial tables. `0005_native_currency` adds `user_profiles.default_currency`, `workspaces.currency`, and `financial_datasets.currency`, all defaulting to `USD`. Existing financial records, hashes, allocations, reviews, and audit rows are not rewritten. `amount_cents` remains the integer minor-unit amount for every supported two-decimal currency.

## Commands

From `backend/`, with `backend/.venv` and a configured `DATABASE_URL`:

```bash
alembic current
alembic upgrade head
```

`alembic downgrade` of `0002_financial_workflow` drops only the tables and functions added by that revision. Do not run it against a database that already holds financial data you need to keep.

The API process does not create tables. Startup does not connect.

## Ownership

Every financial row carries `workspace_id`. `financial_datasets.owner_id` must equal `workspaces.owner_id`. A trigger named `ledgerguard_dataset_owner` rejects a mismatch. Runs, files, records, jobs, decisions, allocations, investigations, integrity rows, reviews, audit events, execution events, checkpoints, and model attempts reference the dataset or run through composite foreign keys on `(id, workspace_id)`. A row in one workspace cannot point at a row in another.

The signed-in user is the token subject. Request bodies do not accept `owner_id` or `user_id`.

## Entity relationships

```text
workspaces
  └── financial_datasets
        ├── source_files
        ├── financial_records
        └── reconciliation_runs
              ├── reconciliation_jobs
              ├── reconciliation_decisions
              │     └── financial_allocations
              ├── investigations
              ├── integrity_verifications
              ├── review_requests
              │     └── review_decisions
              ├── execution_events
              ├── run_checkpoints
              └── model_attempts
workspaces
  └── audit_events
```

| Table | Role |
| --- | --- |
| `financial_datasets` | Named book set, fingerprint, record count, and owner. |
| `source_files` | Original CSV or JSON bytes, SHA-256, filename, size, and row count. |
| `financial_records` | Immutable source rows. Amounts are integer cents. |
| `reconciliation_runs` | Lifecycle, processing mode, policy versions, budget, and progress. |
| `reconciliation_jobs` | Queue row, lease, worker id, fence, and attempt count. |
| `reconciliation_decisions` | One matcher or review outcome per decision key. |
| `financial_allocations` | Authorized cents. Insert-only. |
| `investigations` | Investigator and verifier turns that were persisted. |
| `integrity_verifications` | Gate verdict stored beside the decision. |
| `review_requests` | Open or decided human-review items. |
| `review_decisions` | One reviewer action and comment. |
| `audit_events` | Append-only application audit. |
| `execution_events` | Ordered dashboard events for one run. |
| `run_checkpoints` | Versioned `checkpoint-v1` payloads. |
| `model_attempts` | Reserved, completed, or failed model calls. |

Primary keys are UUIDs. Timestamps are timezone-aware and stored in UTC. Amount columns are `bigint` cents. Lifecycle checks reject values outside the lists in [api-contract.md](api-contract.md).

## Immutability

Triggers reject updates and deletes of source records, allocations, audit events, and completed model attempts. A checkpoint insert with a version less than or equal to the newest version for that run is rejected. An allocation that would exceed the source amount, or that names an unknown record, is rejected inside the same transaction. The allocation trigger locks the source row.

These triggers still fire for the table owner. They do not stop a privileged administrator who can disable triggers. That distinction is in [audit-logs.md](audit-logs.md).

## Row Level Security

Row Level Security is enabled and forced on the financial tables. The `authenticated` role receives `SELECT` only, and only for rows whose workspace is owned by `auth.uid()`. It cannot insert, update, or delete financial rows, including allocations and audit events. `anon` has no privileges.

The session-pooler login used by the API is the privileged `postgres` role. That role bypasses Row Level Security even when it is forced. Every financial route therefore checks the workspace owner from the verified token subject before it reads or writes. A background worker claims a job by its primary key and then uses the workspace id stored on that job. It does not accept a workspace id from a client.

## Where this was applied

On 10 December 2026 the configured LedgerGuard database moved from `0001_profiles_workspaces` to `0002_financial_workflow`. Later revisions `0003_usage`, `0004_usage_permissions`, and `0005_native_currency` were applied. After `0005_native_currency`, existing profiles, workspaces, and datasets remained USD, and financial record counts were unchanged. The URL was not printed.

Automated migration, locking, and isolation tests use a temporary local PostgreSQL 16 cluster. They do not use the hosted database. The local cluster result and the hosted schema check are separate.
