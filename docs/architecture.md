# LedgerGuard architecture

**Status: partial.** The FastAPI process, health check, configuration, logging, and error handling exist. Authentication, the data model, agents, matching, and the orchestrator are still design. Directory names without an implementation note below are reserved locations.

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

Planned home: `backend/app/matching/`.

The matcher should link records with rules that can be unit-tested without a model. Initial rule families to design later:

- Exact amount, currency, and a shared reference.
- One-to-many links where several invoices sum to one settlement, within an explicit tolerance and date window.
- Many-to-one links where several cash movements settle one invoice.
- Duplicate detection for the same source row imported twice.
- Sign and direction checks so a payment is not matched to another payment.

A rule match should record which rule fired and the row identifiers it used. Anything the rules cannot settle goes to investigation. The matcher must not call Gemini.

### Discrepancy investigator

Planned home: `backend/app/agents/`, with model access isolated in `backend/app/llm_client/`.

The investigator is the Gemini-backed agent. Its planned input is the unmatched or ambiguous canonical records, plus the tool results it is allowed to request. Its planned output is a structured proposal: link, exception, or insufficient evidence, with citations to record identifiers. Free-form prose can accompany the proposal. It cannot be the only result.

Tools in `backend/app/tools/` are planned as the only way the investigator reads records or runs arithmetic. The tool boundary should refuse arbitrary code execution and refuse access to secrets.

### Independent verifier

Planned home: `backend/app/agents/`, as a separate role from the investigator.

The verifier checks a proposal against source rows and constraints. It should see the proposed links and the cited records. It should not treat the investigator's explanation as evidence. A verifier pass means the cited rows exist, the amounts and currencies support the proposal, and the rows are not already consumed by another accepted link. A verifier failure sends the item to human review together with both outcomes.

Using a second model call for the verifier is an open design choice. The independence requirement is logical: separate prompt, separate decision, no shared scratchpad. The first implementation milestone that builds this component should record which choice it made.

### Integrity checks

Planned home: `backend/app/integrity/`.

Integrity checks are deterministic and sit after matching and verification. Planned checks include:

- A link's signed amounts balance within the stated tolerance.
- Currency is consistent, or an explicit conversion record exists.
- A source row is not used by two accepted links.
- Period boundaries are respected when the run declares a period.
- The count and total of imported rows still match the intake hash.
- An exception does not silently drop amount.

If a check fails, the item cannot move to an accepted state. Agent agreement does not override a failed check.

### Human review

Planned surfaces: API routes under `backend/app/routes/`, and a Next.js review UI under `frontend/`.

A reviewer should see the source rows, the rule or proposal that fired, the verifier outcome, and the integrity outcome. The reviewer's decision should be stored as its own event. The foundation milestone does not define the screen or the endpoint beyond the placeholder list in [api-contract.md](api-contract.md).

### Orchestrator and failure recovery

Planned home: `backend/app/orchestrator/`.

Orchestration is a custom Python state machine. No third-party agent graph framework is part of the plan. A reconciliation run should move through named states:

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

### Security boundary

Home: `backend/app/security/`. The package exists and does not yet verify tokens.

Secrets come from the environment, never from source. Names and safe defaults are listed in `backend/.env.example`. The running API does not return those values. Financial records are sensitive even in a hackathon prototype, and synthetic data should be the default for demos.

### Authentication

**Status: planned. Not implemented.** The full design is in [authentication.md](authentication.md).

Supabase Auth is the identity provider. LedgerGuard will not store passwords itself. The future frontend uses the publishable key. The API verifies Supabase access tokens for signature, issuer, audience, and expiration, then authorizes with the token subject. Client-supplied user ids are not authorization.

PostgreSQL Row Level Security is planned on user-owned financial tables. The backend also checks ownership. If a later path uses a privileged database role that bypasses Row Level Security, that path still enforces the same ownership rules.

Required flows, all still unbuilt, include email and password registration and login, Google and GitHub OAuth on localhost and production, email verification and resend, forgot password, recovery, secure reset, change password, persistent sessions, refresh, logout, protected routes, and profile management. Expired sessions, invalid recovery links, cancelled OAuth, and provider errors must be handled explicitly. Each user's financial data stays isolated.

OAuth client secrets stay in Supabase and the provider dashboards. `SUPABASE_KEY` remains a legacy placeholder and is not a privileged server key. No privileged Supabase secret is part of this backend.

Authentication has to pass real end-to-end tests on localhost and on the production website before submission. That testing has not started.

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

Pytest is configured and covers the health API, configuration, and CORS. Chaos tests are not written. The current suite does not call a database, Supabase, or Gemini.

### Evaluation

Planned homes: `eval/datasets/`, `eval/baselines/`.

A ground-truth case should contain synthetic source records and the expected disposition of each item: matched, exception, or needs review. The harness should compare system output with that label. Baselines are saved outputs of a named system version so later changes can be compared. Until a harness and a dataset exist, the project has no accuracy, latency, or cost figures.

## What is implemented

- FastAPI application in `backend/app/main.py`, version 0.1.0.
- `GET /health`, Swagger UI at `/docs`, and the OpenAPI schema at `/openapi.json`.
- Environment configuration, JSON logs, and JSON error responses.
- Backend Pytest suite.

The health check reports process liveness only. It does not claim that authentication, the database, or Gemini is available.

## What is intentionally absent

- Authentication endpoints, Supabase Auth calls, and OAuth applications.
- A Next.js app and protected frontend routes.
- Supabase clients, SQL migrations, Row Level Security, and live credentials.
- A Gemini client and prompts.
- Agent, matcher, verifier, integrity, and orchestrator code.
- Sample customer data.

When a later milestone implements a box in the diagram, update this document in the same change and move that box from "planned" to "implemented," with the module path that actually contains the code.
