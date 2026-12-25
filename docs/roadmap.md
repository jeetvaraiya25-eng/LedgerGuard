# LedgerGuard roadmap

**Status: the application is deployed and partially verified.** Authentication code is in place and is not fully verified. The matcher, investigator, verifier, integrity gate, resilience layer, persistent financial workflow, and workspace screens exist. A signed-in production session completed synthetic reconciliation and a supported human approval. Live inbox, OAuth consent completion, and several authentication flows remain open. Hackathon submission materials are still owner-led.

Dates below are sequencing, not delivery commitments. The hackathon submission window ends December 31, 2026. Official rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules

## How to read status

| Status | Meaning |
| --- | --- |
| Complete | The work is in the repository and was exercised by tests or a local run. |
| Partial | Some of the milestone is in the repository. The rest is not started. |
| Not started | No implementation for this work. |
| Blocked on owner | Waiting for an explicit instruction before any work begins. |

## Milestone 0 — Project foundation

**Status: complete.**

- Git repository on `main` with the GitHub remote for `jeetvaraiya25-eng/LedgerGuard`.
- Directory layout for backend, frontend, evaluation, and docs.
- `AGENTS.md`, `README.md`, architecture notes, this roadmap, and the initial API and setup notes.
- `.gitignore` and `backend/.env.example` with no credentials.

## Milestone 1 — Backend skeleton

**Status: complete.**

- Python 3.12 virtual environment instructions and `backend/requirements.txt`.
- FastAPI application `LedgerGuard API` 0.1.0 with `GET /health`, OpenAPI at `/docs` and `/openapi.json`.
- Pydantic Settings, structured logging, and a consistent JSON error body.
- Pytest coverage for health, configuration, and CORS. Tests do not call external services.
- The process starts without database, Supabase, or Gemini credentials.
- Authentication is documented in [authentication.md](authentication.md). The auth screens and token checks landed in a later milestone.

## Database foundation

**Status: complete.** This work landed before the authentication flows. It does not replace that milestone.

- SQLAlchemy and psycopg connection handling, with TLS required and no connection at import time.
- Alembic revision `0001_profiles_workspaces`.
- `user_profiles` and private `workspaces`, with foreign keys, checks, and indexes.
- Row Level Security policies for the `authenticated` role.
- `GET /health/ready`.
- No profile or workspace HTTP routes and no authentication tests in that change. Financial tables arrived later in the canonical-records milestone.

The hosted migration was applied to the configured LedgerGuard Supabase database. A later check, using the saved `DATABASE_URL` with no temporary override, connected over client TLS, `SELECT 1` returned 1, and Alembic stayed at `0001_profiles_workspaces`. The same tables, forced RLS policies, and `authenticated` grants were still present. `GET /health/ready` on the running API returned HTTP 200. A GoTrue health request returned HTTP 200. The `postgres` pooler role bypasses Row Level Security. Application ownership checks now live on the account routes.

## Frontend foundation

**Status: complete.** Sign-in was added in the authentication milestone.

- Next.js 16 App Router application in `frontend/`, with TypeScript, Tailwind CSS, ESLint, and shadcn/ui.
- Public landing page at `/`, with light, dark, and system themes.
- Shared layout pieces for a future application shell. `/dev/shell` is development-only and returns 404 in production.
- Typed client for `GET /health` and `GET /health/ready`. The public page does not depend on the API.

## Milestone 2 — Authentication

**Status: code in place, with auth fixes and Playwright. Live provider and production checks are still open.**

This milestone comes before any protected financial-data endpoint. The permanent requirements are in [authentication.md](authentication.md). Supabase Auth is the identity provider. LedgerGuard does not build a separate password store.

The application now includes:

- Email and password registration and login.
- Google and GitHub OAuth on localhost and on the production website.
- Email verification, resend, forgot password, recovery, secure reset, and change password for eligible users.
- Persistent sessions, automatic refresh, logout, and clear handling of expired sessions, invalid recovery links, cancelled OAuth, and provider errors.
- Protected frontend routes, backend verification of Supabase access tokens, and user profile management.
- Token checks for signature, issuer, audience, and expiration.
- Authorization from the verified token subject. Client-supplied user ids are not trusted.
- PostgreSQL Row Level Security plus backend ownership checks. A privileged database credential that bypasses Row Level Security still has to enforce authorization in the backend.
- Isolation of each user's financial data.

Exit criteria include real end-to-end authentication tests on localhost and on the deployed production site. Automated tests cover token rejection and ownership with fake keys and an in-memory store. Inbox delivery, Google consent, GitHub consent, and production redirects have not been recorded as passing. Authentication is complete when those flows succeed in both environments.

## Milestone 3 — Canonical records and storage

**Status: complete for CSV and JSON.** Alembic revision `0002_financial_workflow` adds the financial tables. Uploads and the sample dataset endpoint store synthetic or caller-supplied canonical rows. See [database.md](database.md) and [financial-ingestion.md](financial-ingestion.md).

- Schema for source documents and canonical financial records, scoped to a workspace owned by the token subject.
- Financial record storage. The configured Supabase database was upgraded from `0001_profiles_workspaces` to `0002_financial_workflow` on 10 December 2026. Profile and workspace tables were left in place.
- Intake rejects an invalid file instead of dropping rows. Duplicate raw-row hashes are kept for the matcher.
- Tests use synthetic rows and a temporary local PostgreSQL cluster. They do not sign in as a real person.

Live inbox, OAuth, profile save, and production authentication remain open. The financial routes still require a verified token. The automated isolation tests mock that token.

## Milestone 4 — Deterministic matching

**Status: partial.** The engine is in `backend/app/matching/`. The worker persists its decisions. There is no separate matching HTTP route. See [matching.md](matching.md).

- Rule-based linker for exact, fuzzy, split, batch, duplicate, and supported exception cases.
- Structured evidence and an investigation payload for cases the rules do not settle.
- Pytest coverage for the rules, including near-miss cases that must remain unresolved.

## Milestone 5 — Orchestrator

**Status: partial.** The in-memory investigation machine is `backend/app/orchestrator/`. See [agents.md](agents.md).

- Explicit states from deterministic matching through verification and coordination.
- Budgets for calls, time, tools, and payload size. A limit escalates the remaining records.
- The worker persists checkpoints and resumes a run. See [workers.md](workers.md).

## Milestone 6 — Discrepancy investigation

**Status: partial.** The Gemini client and fake provider are in `backend/app/llm_client/`. Live calls stay skipped until `LEDGERGUARD_LIVE_GEMINI=1` and a key are both present.

- Structured investigator turn and read-only case tools.
- Fake-provider tests, including prompt injection and budget stops.
- One live smoke call and a 6-call synthetic comparison succeeded on `gemini-3.5-flash`. See [agents.md](agents.md). Cost is unavailable.

## Milestone 7 — Independent verification and integrity

**Status: partial.** The verifier, coordinator, and integrity gate exist. Audit events and integrity rows are now stored. See [integrity.md](integrity.md) and [audit-logs.md](audit-logs.md).

- Verifier verdicts are `SUPPORTED`, `UNSUPPORTED`, `INSUFFICIENT_EVIDENCE`, and `CONFLICTING_EVIDENCE`.
- Policy `integrity-v1` recomputes totals and evidence. Agent agreement cannot authorize a weak proposal.
- An explicit partial can be authorized. A silent shortfall stays in review.

## Milestone 8 — Review API and frontend

**Status: partial.** The review API and the review screen exist. A signed-in production approval of a supported partial was confirmed. Other review actions and live authentication remain separately recorded. See [frontend.md](frontend.md) and [review-workflow.md](review-workflow.md).

- Review queue data is available from `GET /workspaces/{workspace_id}/reviews` and `GET /reviews/{review_id}`.
- `POST /reviews/{review_id}/decision` records a decision for the token subject and rechecks the integrity gate. See [review-workflow.md](review-workflow.md).

## Milestone 9 — Chaos tests

**Status: partial.** In-process fault injection, retries, a process-local circuit breaker, file checkpoints, and a PostgreSQL worker exist. See [chaos-lab.md](chaos-lab.md), [resilience.md](resilience.md), and [workers.md](workers.md). The Resilience Lab page calls the experiment route. The route stays off unless `CHAOS_EXPERIMENTS_ENABLED` is true, and the page then shows that it is disabled.

- Fake-provider scenarios cover rate limits, timeouts, provider outage, malformed output, tool failure, interruption, and budget exhaustion.
- A corrupted checkpoint is rejected. Restored grants are rechecked by the integrity gate.

## Milestone 10 — Evaluation harness

**Status: partial.** The generator, the grader, the reference adapters, and the deterministic matcher adapter exist. The benchmarks page shows those recorded figures. It does not call a benchmark API and it does not reveal labels.

- Synthetic labelled datasets under `eval/datasets/`. The generator is `eval/generator/`. `eval/datasets/v1/` is the committed small sample. Medium and large sets are generated on demand. See [datasets.md](datasets.md).
- A runner that compares predictions with those labels. `eval/harness/` grades prediction files and can run the `abstain`, `exact`, and `deterministic` adapters. See [evaluation.md](evaluation.md).
- Saved baselines under `eval/baselines/` from the abstain and exact reference runs. They are not a product score.
- Synthetic matcher measurements live in [matching.md](matching.md), with the dataset and command recorded. They are not a real-world accuracy claim.

## Milestone 11 — Hackathon submission

**Status: not started. Blocked on owner.**

- The production site is deployed. Submission still needs the remaining authentication checks, the demo video, and the Devpost entry.
- Setup steps a judge can follow.
- Architecture summary kept consistent with the code.
- Technical walkthrough video.
- Authentication demonstrated on localhost and production, with the checklist in [authentication.md](authentication.md) actually executed.
- Devpost submission that credits third-party components and does not claim results the repo cannot reproduce.

## Working rules for every milestone

- Update `README.md` status when a planned feature becomes real.
- Keep secrets and private financial files out of Git.
- Credit new libraries, models, and templates in the README disclosure section.
- Prefer synthetic data for fixtures, demos, and evaluation.
- Leave the next milestone untouched until the owner requests it.
