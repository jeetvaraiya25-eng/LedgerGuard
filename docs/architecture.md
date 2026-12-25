# LedgerGuard architecture

**Status: partial.** The FastAPI process, health checks, profile and workspace tables, financial tables, authentication screens, the workspace dashboard, the generator, the harness, the matcher, the investigator, the verifier, the integrity gate, the standalone worker, the optional combined worker, and the review API exist. Native ingestion accepts USD, INR, EUR, GBP, AED, SGD, CAD, and AUD. Each workspace has one immutable currency. Amounts are not converted. The free Render and Vercel hosts are deployed. A signed-in production session completed synthetic reconciliation and a supported human approval, then completed native INR and EUR synthetic workflows. Live inbox, OAuth consent, and a full live model benchmark remain open.

## Purpose

LedgerGuard should reconcile three sources of financial truth:

- Bank statements, which record cash movement.
- Accounting ledgers, which record what the books say.
- Invoices, which record what was billed or billed to the organization.

The output of a run should be a set of accepted links, a set of explained breaks, and a queue of items a person still has to decide. Every accepted non-deterministic decision should be traceable to source rows, a verifier outcome, and an integrity result.

## Design principles

- Deterministic rules run before any model call.
- The model proposes. It does not post, and it does not outrank an integrity failure.
- The component that investigates a discrepancy is not the component that verifies it.
- Human review is a required state for unresolved and disputed items.
- Orchestration state is explicit and recoverable.
- Evaluation uses labelled cases. Unpublished or fabricated scores are not part of the design.
- Private financial records stay out of Git.

## Planned runtime

```mermaid
flowchart TD
  sources["Bank statements, ledgers, invoices"]
  intake["Intake and normalization"]
  match["Deterministic matcher"]
  investigate["Discrepancy investigator"]
  verify["Independent verifier"]
  integrity["Integrity checks"]
  human["Human review"]
  result["Accepted links, exceptions, audit trail"]
  sources --> intake --> match
  match -->|"matched by rule"| integrity
  match -->|"unmatched or ambiguous"| investigate --> verify --> integrity
  integrity -->|"pass"| result
  integrity -->|"fail, dispute, or needs judgment"| human --> result
```

The orchestrator, described below, owns the transitions in this diagram. Workers are planned for batches that should not block an HTTP request. The frontend is planned as the place a reviewer inspects evidence and records a decision.

## Component map

### Intake and canonical records

**Status: CSV and JSON.** The implementation is `backend/app/finance/ingest.py`. The format is in [financial-ingestion.md](financial-ingestion.md).

A bank statement, ledger, or invoice file becomes canonical records with a stable identifier, source type, integer cents, currency, date, counterparty, reference, description, direction, and a raw-row hash. The original bytes stay on `source_files`. A validation failure rejects the file and writes an audit event. PDF, OCR, and Excel are not implemented.

### Deterministic matcher

**Status: in memory.** The implementation is `backend/app/matching/`. The algorithm, limits, and synthetic measurements are in [matching.md](matching.md).

The matcher links records with rules that are unit-tested without a model:

- Exact amount, currency, normalized reference, normalized counterparty, and cash-v1 direction.
- A bank date one to four days away when the rest of the trio is exact.
- A fuzzy counterparty only when the normalized reference already matches and the candidate is unique.
- One payment settling several invoices, and several payments settling one invoice, when one subset sums exactly.
- Several ledger lines that sum to one bank row and one invoice.
- Duplicate detection by raw-row hash, without deleting either copy.
- Supported exceptions for a missing source, a wide date gap, ambiguity, and conflicting references.

A rule match records the rule id, the row identifiers, and source-field evidence. Partial payments and amount gaps are escalated together because the input rows look the same. The matcher does not call Gemini. The worker persists its decisions after the integrity gate runs again.

### Discrepancy investigator

**Status: in memory.** The implementation is `backend/app/agents/` and `backend/app/llm_client/`. The contract is in [agents.md](agents.md).

The investigator receives only cases the matcher did not auto-resolve. Source text is untrusted data. Tools in `backend/app/tools/` are read-only and limited to that case. The structured turn can propose integer-cent allocations. A summary is not treated as evidence. Gemini is optional. Tests use a fake provider. A missing key does not invent a settlement.

### Independent verifier

**Status: in memory.** The verifier is a second model call with a separate instruction. It does not receive the investigator summary and it cannot commit allocations. The default model id is the same `gemini-3.5-flash` used by the investigator, so the two calls are not statistically independent. The coordinator in `backend/app/agents/coordinator.py` still requires the Phase 8 books check. A supported proposal stays a review-gated candidate until Phase 10. Verifier disagreement, insufficient evidence, and an ambiguous shortfall stay in human review.

### Integrity checks

**Status: in memory.** The implementation is `backend/app/integrity/`. The contract is in [integrity.md](integrity.md).

The gate recomputes hashes, cent totals, directions, and evidence patterns from the source rows. Matcher scores and model agreement do not authorize a settlement. A failed check leaves the previous commitments unchanged. Period boundaries and currency conversion are still not checked.

### Human review

**Status: API and review screen.** Routes are in `backend/app/routes/finance.py`. The screen is `/app/reviews`. The rules are in [review-workflow.md](review-workflow.md).

A reviewer can read the source rows, the proposal, the verifier outcome, and the integrity outcome. Approval reloads the source rows and current allocations and calls the integrity gate again. Hard financial failures stay rejected. The reviewer id is the token subject.

### Orchestrator and failure recovery

**Status: persisted by the worker.** `backend/app/orchestrator/machine.py` still runs the matcher and the bounded investigation. `backend/app/workers/` claims a PostgreSQL job, resumes from `run_checkpoints`, and commits decisions. Lifecycle states are in [api-contract.md](api-contract.md). No third-party agent framework is used.

The longer product state list remains the design for a later persisted run:

| State | Meaning |
| --- | --- |
| `received` | Inputs are stored and not yet normalized |
| `normalized` | Canonical records exist for every parsed row |
| `matched` | Deterministic matching has finished |
| `investigating` | Unresolved items are with the investigator |
| `verifying` | Proposals are with the verifier |
| `integrity_check` | Deterministic financial checks are running |
| `awaiting_human_review` | A person must decide before the run can finish |
| `completed` | Every item is accepted, excepted, or explicitly waived |
| `failed` | The run stopped on an error that was not recovered |
| `recovering` | The run is resuming from the last committed state |

Transitions should be idempotent. A retry of a completed match should not create a second link. Transient Gemini and database errors should retry with backoff and a bounded attempt count. Exhausted retries should land in `failed` or `awaiting_human_review`, depending on whether a person can still resolve the item from the evidence already stored.

Workers in `backend/app/workers/` are the planned place for asynchronous execution of matching, investigation, and evaluation. They are not required for the foundation.

### Database

**Status: profile, workspace, and financial schema.** Connection code is in `backend/app/database/`. Migrations are in `backend/alembic/`. The entity model is in [database.md](database.md).

The API uses SQLAlchemy 2 and psycopg 3. `DATABASE_URL` is read from settings, normalized to `postgresql+psycopg`, and required to use TLS (`sslmode=require` or stronger). The engine is created on first use, with `pool_pre_ping`, hidden SQL parameters, a 10 second connect timeout, and a small pool for the Supabase free tier. Pool identity is a hash, so a URL string is not kept as a cache key. Engine, pool, dialect, and psycopg loggers stay at WARNING. Sessions commit on success, roll back on failure, and always close. A driver failure becomes `DatabaseUnavailable`, whose text is fixed and does not include the URL. Startup does not connect and does not create tables.

`GET /health` does not touch the database. `GET /health/ready` runs `SELECT 1`. A missing or unreachable database returns HTTP 503 without connection details. With the saved local configuration, the live process returned HTTP 200 and `{"status":"ready","database":"connected"}`. The client connection to the session pooler used TLS. `pg_stat_ssl` on the Postgres backend can still be false because the pooler terminates TLS.

Applied tables:

| Table | Purpose | Delete behavior |
| --- | --- | --- |
| `user_profiles` | One row per Supabase Auth user. No password or token columns. `id` references `auth.users.id`. | Deleting the auth user deletes the profile. |
| `workspaces` | Private workspace owned by one profile. | Deleting the profile deletes its workspaces. |

The migration does not create or alter `auth.users`. Row Level Security is enabled and forced on both application tables. Policies allow the `authenticated` role to read and change only rows whose id or `owner_id` equals `auth.uid()`. `anon` has no privileges. `authenticated` does not receive `TRUNCATE`.

The session-pooler login in `DATABASE_URL` is the privileged `postgres` role. That role bypasses Row Level Security. Profile, workspace, and financial HTTP routes therefore filter by the verified token subject. A less privileged runtime role is still a later change. Financial tables also force Row Level Security and grant the `authenticated` role select-only access. See [database.md](database.md).

### Security boundary

Home: `backend/app/security/`. Access tokens are verified with the project JWKS using ES256 or RS256, audience `authenticated`, and issuer `{SUPABASE_URL}/auth/v1`. HS256 is not accepted. A failure to fetch the JWKS is `503 auth_unavailable`. A rejected token stays `401 unauthenticated`. The profile foreign key targets `auth.users`, which stays a Supabase-owned table. The ORM registers that table only so a profile insert can be ordered. Alembic does not create or alter it.

Secrets come from the environment, never from source. Names and safe defaults are listed in `backend/.env.example`. The running API does not return those values. Settings validation errors and `model_dump()` hide secret fields. Log records pass through redaction before they are formatted. Financial records are sensitive even in a hackathon prototype, and synthetic data should be the default for demos.

### Authentication

**Status: screens, cookies, and token checks exist. Live profile, workspace, isolation, and production checks are not complete.** The full design is in [authentication.md](authentication.md).

Supabase Auth is the identity provider. LedgerGuard will not store passwords itself. The future frontend uses the publishable key. The API verifies Supabase access tokens for signature, issuer, audience, and expiration, then authorizes with the token subject. Client-supplied user ids are not authorization.

Row Level Security is enabled on `user_profiles`, `workspaces`, and the financial tables. The current database login bypasses those policies, and the account and financial routes enforce ownership from the verified token subject.

The screens cover email and password registration and login, Google and GitHub OAuth, email verification and resend, forgot password, recovery, reset, change password, sessions, refresh, logout, protected routes, and profile management. Google, GitHub, recovery, production, and live profile isolation are not fully verified. Expired sessions, invalid recovery links, cancelled OAuth, and provider errors stay explicit. Each user's financial data stays isolated.

OAuth client secrets stay in Supabase and the provider dashboards. `SUPABASE_KEY` remains a legacy placeholder and is not a privileged server key. No privileged Supabase secret is part of this backend.

Authentication has to pass real end-to-end tests on localhost and on the production website before submission. A real Safari password sign-in reached the account page and survived refresh. The signed-in production workspace loaded. Live inbox, OAuth consent completion, password reset, logout-then-deny, and two-user production isolation are still open.

### Chaos testing

Planned home: `backend/tests/`, with scenarios that target the orchestrator once it exists.

The chaos suite should inject faults and assert state, not merely assert that an exception was raised. Candidate scenarios for a later milestone:

- Truncated or empty source file.
- Duplicate upload of the same file.
- Gemini timeout and a retry that eventually succeeds.
- Gemini failure that exhausts retries.
- Verifier rejection of an investigator proposal.
- Integrity failure after both agents accept a link.
- Worker interruption after matching and before verification, followed by recovery from the last state.

Pytest covers the health API, configuration, CORS, database URL handling, readiness, schema validation, ingestion, and the financial workflow against a temporary local PostgreSQL cluster. Those tests do not open the hosted database. Chaos tests use a fake provider. The ordinary suite does not call Gemini.

### Evaluation

**Status: generator, harness, reference baselines, and a deterministic matcher adapter.** The generator is `eval/generator/`. The committed sample is `eval/datasets/v1/`. The grader is `eval/harness/`. Reference runs of an abstaining adapter and an exact-match adapter are in `eval/baselines/`. The production matcher is scored through the `deterministic` adapter. The schema and commands are in [datasets.md](datasets.md), [evaluation.md](evaluation.md), and [matching.md](matching.md).

Inputs are fictional bank, ledger, and invoice records. Labels live in a sibling directory. The harness opens them only after a prediction exists. That order is not an access-control boundary. The sample is not a real bank format. Synthetic scores are not a product accuracy claim.

## Frontend

**Status: public site, authentication, and workspace screens.** The Next.js App Router app is in `frontend/`. Route inventory, the design system, and the API client are in [frontend.md](frontend.md).

The visual system uses navy, blue, and slate tokens in `frontend/app/globals.css`, Geist for text, and shadcn/ui primitives. Light is the default. Dark is available. The preference is stored under `ledgerguard-theme` and is not a session. Statuses use an icon and a word, not color alone.

`/` is the public landing page. It describes deterministic matching, investigation, verification, the integrity gate, human review, and evaluation. It states that LedgerGuard does not execute payments. Sign-in links to `/login`.

`/app` requires a session and calls the financial API. `/dev/preview` renders the same screens with a labeled synthetic demonstration and returns 404 in production. `/dev/shell` is the same production 404.

`frontend/lib/api/client.ts` calls the health routes and the authenticated financial routes. The base URL is `NEXT_PUBLIC_API_BASE_URL`, defaulting to `http://localhost:8000`. Requests time out, do not retry, and send the session access token in the `Authorization` header. The client does not read `localStorage` for a token and does not log secrets. The browser origin must be `http://localhost:3000` so it matches the API CORS allowlist.

## What is implemented

- FastAPI application in `backend/app/main.py`, version 0.1.0.
- Next.js public site and workspace screens in `frontend/`. See [frontend.md](frontend.md).
- `GET /health`, `GET /health/ready`, Swagger UI at `/docs`, and the OpenAPI schema at `/openapi.json`.
- Environment configuration, JSON logs, and JSON error responses.
- Alembic migration `0001_profiles_workspaces` for `user_profiles` and `workspaces`, including Row Level Security.
- Backend Pytest suite.
- Authentication screens, cookie sessions, and backend token checks. Production login, signup, and recovery pages are deployed. Live inbox, OAuth consent completion, password reset, and logout-then-deny remain open.
- Synthetic dataset generator in `eval/generator/` and the small sample in `eval/datasets/v1/`.
- Evaluation harness in `eval/harness/`, plus reference baseline reports in `eval/baselines/`.
- In-memory deterministic matcher in `backend/app/matching/`, with a harness adapter named `deterministic`.
- In-memory investigator, verifier, coordinator, and orchestrator. See [agents.md](agents.md). One live smoke call and a 10-record comparison succeeded.
- In-memory integrity gate. See [integrity.md](integrity.md).
- In-process resilience controls and chaos experiments. See [resilience.md](resilience.md) and [chaos-lab.md](chaos-lab.md). The circuit breaker is process-local.
- Financial tables, CSV and JSON ingestion, a PostgreSQL job queue, persistent checkpoints, human review, append-only audit events, and authenticated execution-event streaming. See [database.md](database.md), [workers.md](workers.md), [review-workflow.md](review-workflow.md), and [audit-logs.md](audit-logs.md).

`GET /health` reports process liveness only. `GET /health/ready` reports database connectivity only. Neither route claims that authentication or Gemini is available.

## What is intentionally absent

- A completed live authentication proof. Screens, cookies, and token checks exist. Inbox delivery, OAuth consent completion, password reset, password change, logout-then-deny, and two-user production isolation are still open. See [authentication.md](authentication.md). The financial API tests use a fixture token subject and a local database. They are not that proof.
- A least-privilege runtime database role. The pooler role still bypasses Row Level Security, and the backend checks ownership itself.
- A full live benchmark. Production live runs used `gemini-3.6-flash`. The investigator and verifier returned genuine responses on small synthetic sets. Those runs requested no financial tool and did not improve the deterministic financial result. The key stays out of Git.
- A production chaos experiment. Chaos stays disabled on the hosted API.
- Real customer bank statements, ledgers, or invoices.
- Automatic currency conversion, cross-currency settlement, and live exchange rates. Native ingestion accepts USD, INR, EUR, GBP, AED, SGD, CAD, and AUD inside one workspace currency.

When a later milestone implements a box in the diagram, update this document in the same change and move that box from "planned" to "implemented," with the module path that actually contains the code.
