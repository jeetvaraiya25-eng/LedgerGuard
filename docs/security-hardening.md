# Staging release guide

Use this guide in place of the earlier audit's defaults and migration instructions. The ₹0 host settings are in [free deployment](free-deployment.md). The free hosts are deployed. Local isolation, upload, limit, and redaction tests remain the negative-path evidence. Production checks cover unauthenticated denial, CORS, and the signed-in owner session. Two-user production isolation is still open.

## Enforced limits

Set these optional environment names in Render. Use the same settings across replicas. Positive integer limits use fixed windows measured by the PostgreSQL clock. A day is UTC midnight to midnight. At a window boundary, users can spend the next window's allowance immediately. Rolling rate smoothing and volumetric protection belong at the edge.

| Name | Default | Scope and rationale |
| --- | --- | --- |
| INGRESS_PER_MINUTE | 2400 | Shared API ceiling before JWT verification, including unauthenticated requests. Allows ten users at the full individual rate. |
| INVALID_AUTH_PER_MINUTE | 120 | Shared failed authentication threshold. No forwarded IP headers participate. A sustained flood can consume this shared allowance. |
| API_PER_MINUTE | 240 | Verified user. Allows dashboard polling and parallel navigation. |
| WRITES_PER_MINUTE | 40 | Per user across write methods |
| EXPENSIVE_PER_MINUTE | 15 | Per user across uploads, sample generation, queued runs and simulations. Supports three full sets of five actions per minute. |
| WORKSPACES_PER_DAY | 10 | Workspace create requests per user, including failed submissions that passed authentication |
| RUNS_PER_DAY | 30 | Accepted runs per user across workspaces |
| ACTIVE_PER_USER | 3 | Queued plus processing runs across workspaces. Limits both waiting and simultaneous work. |
| QUEUE_CAPACITY | 30 | Global waiting jobs. Running jobs also require an available worker, one per worker process. |
| RECORDS_PER_DAY | 30000 | Accepted records per user including generated samples. Six full upload datasets. |
| FILES_PER_DATASET | 3 | Up to one CSV or JSON per bank statement, ledger and invoice. Database uniqueness still caps this at three. |
| BYTES_PER_DATASET | 3000000 | Total accepted file bytes, including normalized JSON for direct JSON requests |
| RECORDS_PER_DATASET | 5000 | Total uploaded records in one dataset |
| MAX_MODEL_CALLS | 8 | Per reconciliation. Zero requested calls selects deterministic execution. API schema accepts up to 40 then applies the server ceiling. The UI offers 0–8. |
| AI_WINDOW_SECONDS | 86400 | Shared epoch-aligned period for both AI budgets. Change between windows with an explicit reset plan. |
| AI_USER_CALLS | 80 | Ten fully budgeted runs per user |
| AI_GLOBAL_CALLS | 500 | Application-wide attempts per window, enough for 62 full eight-call runs and four more attempts |
| AI_INPUT_BYTES | 32768 | Serialized prompt, instructions and schema in bytes. Conservative input size control, separate from provider token accounting. |
| GEMINI_MAX_OUTPUT_TOKENS | 2048 | Upper bound on requested generation per call |
| GEMINI_TIMEOUT_SECONDS | 20 | SDK request timeout. One SDK attempt per reservation. Orchestrator retry policy permits up to three attempts with a 30-second retry scheduling deadline. |

The fixed body ceilings are 1,100,000 bytes for upload requests including multipart framing and 65,536 bytes for other mutations. Actual file limit is 1,000,000 bytes and 5,000 rows. One file and one 1 KiB source field per multipart request. Parsing rejects unsupported names, paths, binary content, invalid text, malformed fields and duplicate source records. Temporary parts close after processing. Each file commits independently. A failed later file leaves earlier validated sources available. The UI removes accepted files from the pending list. Requests over the body cap receive 413. File validation can return 422. Time-based quota failures return 429 and Retry-After in seconds. For capacity limits retry after 30 seconds and check progress first.

Limits are estimates for a small judging group. Local database tests exercise 99- and 999-record workflows. The 5,000-record ceiling is a safety boundary, not a hosted capacity claim. Measure peak memory, queue wait, completion time and API latency under simultaneous staging uploads before expanding access.

Production request quotas require APP_ENV=production. PostgreSQL uses atomic counter updates and one row per metric and principal. Successful business quotas commit with the work. Request throttles use independent transactions. CORS preflight and liveness bypass the counter. Configure a front-door traffic limit and restrict direct access if available. Shared database counters alone cannot prevent network saturation or a malicious client exhausting a shared window.

Dataset locks serialize uploads and run submissions. A transaction advisory lock serializes queue admission. Submit an optional UUID request_id to the run route and reuse it when retrying the same user and dataset. The UI generates it per new dataset. An active run returns its existing identifier. A repeat of the original request ID also returns the prior run after completion. A fresh request after completion intentionally permits another run. Worker claims retain SKIP LOCKED, fencing, checkpoints, immutable allocations, the integrity gate and manual review. SIGTERM and SIGINT stop new claims after the current operation finishes. A forced kill uses the existing 120-second lease and three-claim recovery limit.

Each persistent provider attempt including investigation, verification and retries reserves from all applicable budgets before dispatch. The current worker has one Gemini provider. Future secondary providers must use the same reservation wrapper. Reservations survive interruption, including an uncertain dispatch. On exhaustion, deterministic decisions remain subject to integrity checks and unresolved records require review. Count attempts for budget purposes. Provider-reported usage may be incomplete and existing zero aggregates may represent missing telemetry. A prompt byte limit cannot predict exact tokens or charges. Set project API quotas, review Gemini billing controls, restrict the key and configure spend alerts independently. Alerts alone do not enforce a spending cap.

## Deployment after approval

1. Use the same approved release on each service. Keep automatic publication disabled during staging. Confirm a backup and independently copy the approved staging project reference from Supabase. Use separate provider and database settings from production.
2. On Render, use repository root for both Python services. Select Python 3.12.16 via PYTHON_VERSION or retest an available 3.12 patch. Each build runs `python -m pip install -r backend/requirements.txt`. Set APP_ENV=production on both, including controlled staging. Set DATABASE_URL to the approved Supabase PostgreSQL session pooler with TLS and URL-encoded credentials. Set SUPABASE_URL to the same project's HTTPS origin on the API and migration environment. Configure FRONTEND_URL and CORS_ORIGINS with the exact frontend HTTPS origin. Keep CHAOS_EXPERIMENTS_ENABLED=false until authenticated simulation testing. Set LEDGERGUARD_LIVE_GEMINI=1 and GEMINI_API_KEY on the worker only. Choose GEMINI_MODEL and GEMINI_VERIFIER_MODEL validated for that account.
3. In the migration environment only, set MIGRATION_PROJECT_REF independently from the connection string. The remote guard checks the Supabase URL, postgres project username, pooler host suffix, port 5432, postgres database and TLS mode. Only sslmode is accepted as a query setting. Local development and test loopback connections are exempt. Operator approval of the chosen reference remains essential. Run once from the same release with web writes and workers paused.

```sh
cd backend
python -m alembic current
python -m alembic heads
```

Confirm expected revision 0002_financial_workflow for an existing audited database, or a separately confirmed empty staging schema. Stop on drift. Then run the following commands.

```sh
python -m alembic upgrade 0003_usage
python -m alembic current
python -m alembic check
```

Migration 0003_usage creates usage_limits with RLS and revokes client access. It removes direct authenticated workspace inserts so clients must use the API. Confirm the backend pool role retains the necessary permissions. Roll back code only to a compatible revision. Downgrading this migration discards counters and restores direct inserts, so review that separately before any downgrade.

Migration 0004_usage_permissions revokes leftover `service_role` `REFERENCES`, `TRIGGER`, and `TRUNCATE` privileges on `usage_limits`. It does not change counters, columns, or Row Level Security. Downgrade restores only those three `service_role` grants. Migration 0005_native_currency adds default, workspace, and dataset currency columns with a USD server default. It does not rewrite financial records, hashes, allocations, reviews, or audit events. The hosted database is at `0005_native_currency`. Downgrade drops only those new columns and restores the previous three-letter currency check.

4. For the ₹0 deployment, follow [free deployment](free-deployment.md). Start one Render Free web service with `LEDGERGUARD_COMBINED_WORKER=1`. The standalone worker command remains available and must not run beside the combined worker. Use `/health` for liveness and `/health/ready` for database connectivity.
5. Vercel Hobby uses frontend as root, Next.js preset, Node 24.x, `npm ci`, `npm run build` and default server output. Set NEXT_PUBLIC_API_BASE_URL, NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY before the build. Keep backend secrets out of browser variables.
6. In Supabase use https://<frontend-host> as Site URL. Allow /auth/callback with approved next destinations, /auth/confirm and /reset-password on that origin. Google and GitHub must redirect to https://<project-ref>.supabase.co/auth/v1/callback. Confirm Google consent availability, GitHub homepage, Brevo SMTP sender verification, email templates and delivery. Keep provider secrets in Supabase.
7. Verify two disposable identities through browser and API, including profile ownership, refresh, logout denial, reset, cross-user denial, sample and uploaded runs, actual Gemini usage, budget fallback, review, audit, worker interruption, proxy body limits and staging performance. Keep the public judge URL private until those checks pass.

## Changed files in this phase

- Backend under app — config.py, limits.py, main.py, exceptions.py, security/dependencies.py, database/finance.py, database/migration_target.py, finance/attempts.py, finance/datasets.py, finance/ingest.py, finance/persist.py, finance/runs.py, llm_client/gemini.py, routes/finance.py, schemas/finance.py and workers/__main__.py.
- Backend migrations and tests — alembic/env.py, alembic/versions/0003_usage.py, tests/test_database.py, tests/test_finance_ingest.py, tests/test_finance_postgres.py and tests/test_worker_config.py.
- Frontend — components/dashboard/overview-view.tsx, components/reconciliation/new-reconciliation.tsx, components/reconciliation/run-detail-view.tsx, lib/api/client.ts, lib/api/finance.ts and types/finance.ts.
- Documentation — docs/security-hardening.md, docs/production-readiness.md, docs/testing-status.md and docs/workers.md.

## Verification evidence

The local backend passed 148 tests, with live Gemini skipped. The isolated PostgreSQL cluster applied migrations through 0003_usage. A separate read of the local migration graph identified that single head. Tests include a twelve-writer counter race, concurrent duplicate submissions, cross-user resource IDs, queue and active caps, malformed uploads, boundary sizes, global and user AI denial, safe review, signal handling and interrupted job recovery. The global exhaustion case completed with human review and zero provider reservations. No remote migration ran.

The separate evaluation, generator and chaos suites passed 44 tests. The frontend passed 65 unit tests, ESLint, TypeScript and the production build. The first concurrent production browser run passed 101 of 102 tests. The WebKit small-phone anchor landed at 77 px instead of 72 px under concurrent load. The full rerun with two workers passed all 102 with the original assertion. Treat the intermittent five-pixel drift as an outstanding visual observation. Dashboard tests run against local preview fixtures. Local runs provide no evidence of hosted capacity, live inbox delivery or new provider consent.

All 30 dashboard preview cases passed again after the final source-count and token display adjustments. The production browser rerun preceded those two dashboard-only edits. The production build, unit tests, lint and type checking were repeated afterward.
