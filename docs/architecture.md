# LedgerGuard architecture

**Status: partial.** The FastAPI process, health checks, configuration, logging, error handling, the profile/workspace database, authentication screens, the synthetic dataset generator, the evaluation harness, the in-memory deterministic matcher, and the in-memory investigator and verifier exist. Financial tables and persisted orchestration are still design. Directory names without an implementation note below are reserved locations.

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

Planned home: `backend/app/schemas/`, `backend/app/database/`.

Source files arrive in different shapes. Intake should parse each kind into a canonical record with a stable identifier, source type, amount, currency, date, counterparty, reference text, and a hash of the raw input. Original files remain available for citation. Parsing failures should become run errors, not silent drops.

No parser, table, or storage client is implemented.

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

A rule match records the rule id, the row identifiers, and source-field evidence. Partial payments and amount gaps are escalated together because the input rows look the same. The matcher does not call Gemini. It does not write financial tables.

### Discrepancy investigator

**Status: in memory.** The implementation is `backend/app/agents/` and `backend/app/llm_client/`. The contract is in [agents.md](agents.md).

The investigator receives only cases the matcher did not auto-resolve. Source text is untrusted data. Tools in `backend/app/tools/` are read-only and limited to that case. The structured turn can propose integer-cent allocations. A summary is not treated as evidence. Gemini is optional. Tests use a fake provider. A missing key does not invent a settlement.

### Independent verifier

**Status: in memory.** The verifier is a second model call with a separate instruction. It does not receive the investigator summary and it cannot commit allocations. The default model id is the same `gemini-3.5-flash` used by the investigator, so the two calls are not statistically independent. The coordinator in `backend/app/agents/coordinator.py` still requires the Phase 8 books check. A supported proposal stays a review-gated candidate until Phase 10. Verifier disagreement, insufficient evidence, and an ambiguous shortfall stay in human review.

### Integrity checks

**Status: in memory.** The implementation is `backend/app/integrity/`. The contract is in [integrity.md](integrity.md).

The gate recomputes hashes, cent totals, directions, and evidence patterns from the source rows. Matcher scores and model agreement do not authorize a settlement. A failed check leaves the previous commitments unchanged. Period boundaries and currency conversion are still not checked.

### Human review

Planned surfaces: API routes under `backend/app/routes/`, and a Next.js review UI under `frontend/`.

A reviewer should see the source rows, the rule or proposal that fired, the verifier outcome, and the integrity outcome. The reviewer's decision should be stored as its own event. The foundation milestone does not define the screen or the endpoint beyond the placeholder list in [api-contract.md](api-contract.md).

### Orchestrator and failure recovery

**Status: partial.** `backend/app/orchestrator/machine.py` runs the matcher and then the bounded investigation. States for that run are listed in [agents.md](agents.md). Persisted transitions, retries, and crash recovery are not implemented. No third-party agent framework is used.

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

**Status: profile and workspace schema only.** Connection code is in `backend/app/database/`. Migrations are in `backend/alembic/`.

The API uses SQLAlchemy 2 and psycopg 3. `DATABASE_URL` is read from settings, normalized to `postgresql+psycopg`, and required to use TLS (`sslmode=require` or stronger). The engine is created on first use, with `pool_pre_ping`, hidden SQL parameters, a 10 second connect timeout, and a small pool for the Supabase free tier. Pool identity is a hash, so a URL string is not kept as a cache key. Engine, pool, dialect, and psycopg loggers stay at WARNING. Sessions commit on success, roll back on failure, and always close. A driver failure becomes `DatabaseUnavailable`, whose text is fixed and does not include the URL. Startup does not connect and does not create tables.

`GET /health` does not touch the database. `GET /health/ready` runs `SELECT 1`. A missing or unreachable database returns HTTP 503 without connection details. With the saved local configuration, the live process returned HTTP 200 and `{"status":"ready","database":"connected"}`. The client connection to the session pooler used TLS. `pg_stat_ssl` on the Postgres backend can still be false because the pooler terminates TLS.

Applied tables:

| Table | Purpose | Delete behavior |
| --- | --- | --- |
| `user_profiles` | One row per Supabase Auth user. No password or token columns. `id` references `auth.users.id`. | Deleting the auth user deletes the profile. |
| `workspaces` | Private workspace owned by one profile. | Deleting the profile deletes its workspaces. |

The migration does not create or alter `auth.users`. Row Level Security is enabled and forced on both application tables. Policies allow the `authenticated` role to read and change only rows whose id or `owner_id` equals `auth.uid()`. `anon` has no privileges. `authenticated` does not receive `TRUNCATE`.

The session-pooler login in `DATABASE_URL` is the privileged `postgres` role. That role bypasses Row Level Security. Profile and workspace HTTP routes therefore filter by the verified token subject. A less privileged runtime role is still a later change. Financial endpoints do not exist.

### Security boundary

Home: `backend/app/security/`. Access tokens are verified with the project JWKS using ES256 or RS256, audience `authenticated`, and issuer `{SUPABASE_URL}/auth/v1`. HS256 is not accepted. A failure to fetch the JWKS is `503 auth_unavailable`. A rejected token stays `401 unauthenticated`. The profile foreign key targets `auth.users`, which stays a Supabase-owned table. The ORM registers that table only so a profile insert can be ordered. Alembic does not create or alter it.

Secrets come from the environment, never from source. Names and safe defaults are listed in `backend/.env.example`. The running API does not return those values. Settings validation errors and `model_dump()` hide secret fields. Log records pass through redaction before they are formatted. Financial records are sensitive even in a hackathon prototype, and synthetic data should be the default for demos.

### Authentication

**Status: screens, cookies, and token checks exist. Live profile, workspace, isolation, and production checks are not complete.** The full design is in [authentication.md](authentication.md).

Supabase Auth is the identity provider. LedgerGuard will not store passwords itself. The future frontend uses the publishable key. The API verifies Supabase access tokens for signature, issuer, audience, and expiration, then authorizes with the token subject. Client-supplied user ids are not authorization.

Row Level Security is enabled on `user_profiles` and `workspaces`. Financial tables do not exist yet. The current database login bypasses those policies, and the account routes enforce ownership from the verified token subject.

The screens cover email and password registration and login, Google and GitHub OAuth, email verification and resend, forgot password, recovery, reset, change password, sessions, refresh, logout, protected routes, and profile management. Google, GitHub, recovery, production, and live profile isolation are not fully verified. Expired sessions, invalid recovery links, cancelled OAuth, and provider errors stay explicit. Each user's financial data stays isolated.

OAuth client secrets stay in Supabase and the provider dashboards. `SUPABASE_KEY` remains a legacy placeholder and is not a privileged server key. No privileged Supabase secret is part of this backend.

Authentication has to pass real end-to-end tests on localhost and on the production website before submission. A real Safari password sign-in reached the account page and survived refresh. Profile save, workspace access, isolation, and production are still open.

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

Pytest covers the health API, configuration, CORS, database URL handling, readiness, and schema validation. Those tests do not open a hosted database. Chaos tests are not written. The suite does not call Gemini.

### Evaluation

**Status: generator, harness, reference baselines, and a deterministic matcher adapter.** The generator is `eval/generator/`. The committed sample is `eval/datasets/v1/`. The grader is `eval/harness/`. Reference runs of an abstaining adapter and an exact-match adapter are in `eval/baselines/`. The production matcher is scored through the `deterministic` adapter. The schema and commands are in [datasets.md](datasets.md), [evaluation.md](evaluation.md), and [matching.md](matching.md).

Inputs are fictional bank, ledger, and invoice records. Labels live in a sibling directory. The harness opens them only after a prediction exists. That order is not an access-control boundary. The sample is not a real bank format. Synthetic scores are not a product accuracy claim.

## Frontend

**Status: public site and design system.** The Next.js App Router app is in `frontend/`. It is not a signed-in product.

The visual system uses navy, slate, and teal tokens in `frontend/app/globals.css`, Geist for text, and shadcn/ui primitives. Light, dark, and system themes are switched in the browser and stored under `ledgerguard-theme`. That value is a theme preference, not a session. Statuses use an icon and a word, not color alone.

`/` is the public landing page. It describes planned reconciliation, verification, fault-tolerant execution, human review, and evaluation, and it states that those capabilities are not operational. It does not call the API and it has no sign-in control.

`/dev/shell` renders only when `NODE_ENV` is not `production`. A production request returns 404. The shell shows planned module names and does not open financial records.

`frontend/lib/api/client.ts` calls `GET /health` and `GET /health/ready`. The base URL is `NEXT_PUBLIC_API_BASE_URL`, defaulting to `http://localhost:8000`. Requests time out, do not retry, and can accept a caller-supplied access token later. The client does not read `localStorage` for a token and does not log secrets. The browser origin must be `http://localhost:3000` so it matches the API CORS allowlist.

## What is implemented

- FastAPI application in `backend/app/main.py`, version 0.1.0.
- Next.js public site in `frontend/`.
- `GET /health`, `GET /health/ready`, Swagger UI at `/docs`, and the OpenAPI schema at `/openapi.json`.
- Environment configuration, JSON logs, and JSON error responses.
- Alembic migration `0001_profiles_workspaces` for `user_profiles` and `workspaces`, including Row Level Security.
- Backend Pytest suite.
- Authentication screens, cookie sessions, and backend token checks. Live inbox, OAuth consent, and production remain open.
- Synthetic dataset generator in `eval/generator/` and the small sample in `eval/datasets/v1/`.
- Evaluation harness in `eval/harness/`, plus reference baseline reports in `eval/baselines/`.
- In-memory deterministic matcher in `backend/app/matching/`, with a harness adapter named `deterministic`.
- In-memory investigator, verifier, coordinator, and orchestrator. See [agents.md](agents.md). One live smoke call and a 10-record comparison succeeded.
- In-memory integrity gate. See [integrity.md](integrity.md).
- In-process resilience controls and chaos experiments. See [resilience.md](resilience.md) and [chaos-lab.md](chaos-lab.md). The circuit breaker is process-local.

`GET /health` reports process liveness only. `GET /health/ready` reports database connectivity only. Neither route claims that authentication or Gemini is available.

## What is intentionally absent

- A completed live authentication proof. Screens, cookies, and token checks exist. Inbox delivery, OAuth consent, profile save, workspace isolation, logout-then-deny, and production redirects are still open. See [authentication.md](authentication.md).
- Financial tables and a least-privilege runtime database role.
- A full live benchmark. One smoke call and a 10-record comparison succeeded on `gemini-3.5-flash`. The key stays out of Git.
- Persisted agent runs and an API for the matcher. The investigation code is in memory only.
- Real customer bank statements, ledgers, or invoices.

When a later milestone implements a box in the diagram, update this document in the same change and move that box from "planned" to "implemented," with the module path that actually contains the code.
