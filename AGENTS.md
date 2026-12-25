# LedgerGuard

Persistent guidance for anyone working in this repository, including human contributors and coding agents.

## Project overview

LedgerGuard is an autonomous multi-agent financial reconciliation platform for the Zyrelyx Global AI Hackathon 2026. It is intended to reconcile bank statements, accounting ledgers, and invoices using deterministic matching, AI-powered discrepancy investigation, independent verification, human review, financial integrity checks, chaos testing, and reproducible evaluation.

The product goal is a reviewable reconciliation workflow: source documents go in, proposed matches and exceptions come out, and a person accepts anything that deterministic rules and integrity checks cannot settle on their own. The system is a solo project owned by Jeet Varaiya.

The repository contains the project foundation, a FastAPI backend, the profile and workspace database schema, Supabase authentication screens and token checks, a Next.js public site, a synthetic dataset generator, an evaluation harness, and an in-memory deterministic matcher. Agents and financial storage are later milestones. Do not describe planned work as implemented. Do not invent performance metrics, test results, or completed functionality. Authentication is not treated as finished until email delivery, OAuth consent, and production redirects are tested on localhost and production.

## Ownership

- Owner: Jeet Varaiya
- GitHub account: [jeetvaraiya25-eng](https://github.com/jeetvaraiya25-eng)
- Repository: https://github.com/jeetvaraiya25-eng/LedgerGuard
- Entry type: solo hackathon project

## Git and authorship

Before changing this repository:

1. Confirm the working tree is the LedgerGuard Git repository at this project root.
2. Confirm `origin` is `https://github.com/jeetvaraiya25-eng/LedgerGuard.git`.
3. Confirm the effective author name is `Jeet Varaiya`.
4. Confirm the effective author email is `273569897+jeetvaraiya25-eng@users.noreply.github.com` (the GitHub noreply address for account id `273569897`, login `jeetvaraiya25-eng`).
5. If the remote or the effective identity does not match, stop and report the issue. Do not continue.

Authorship rules:

- Never modify Git identity. Do not change `user.name`, `user.email`, or any other Git configuration that affects author or committer identity.
- Use standard local Git commands for commits and pushes.
- Work on the `main` branch.
- Do not add Cursor, Grok, Grok Build, or any other AI agent as a commit co-author. Do not add `Co-authored-by` trailers for coding agents.
- Do not skip Git hooks unless the owner explicitly asks.
- Do not force-push `main`.
- If authentication or attribution fails, stop and report the issue.

## Secrets and financial data

- Never commit secrets, API keys, tokens, passwords, or private financial information.
- `backend/.env.example` may list variable names and safe non-secret defaults. Real secrets belong in an untracked local `.env`.
- Do not commit customer bank statements, ledgers, invoices, exports, or other private datasets.
- Synthetic evaluation data must stay clearly synthetic and free of real account numbers, names, and transaction histories.
- Do not log passwords, access tokens, refresh tokens, authorization headers, or recovery tokens.
- Do not expose secret values through API responses, exception messages, or logs.
- OAuth client secrets belong in Supabase and the provider dashboards, not in Git.

Credential handling is permanent:

- Never print, echo, or log `DATABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_KEY`, `GEMINI_API_KEY`, passwords, or the process environment. Do not run `env`, `printenv`, or `echo` on those variables.
- Database and provider failures are reported by exception type and, for PostgreSQL, SQLSTATE only. Do not print `str(exception)`, tracebacks, or local variables from a connection attempt.
- A diagnostic script must print booleans, status codes, and non-secret names. Before printing, reject the report if it contains a loaded secret.
- SQLAlchemy engine logging stays off. The engine, pool, dialect, and psycopg loggers stay at WARNING even when the application log level is DEBUG. Bound parameters are hidden.
- Do not store a live URL string in Alembic config, logs, cache keys, or exception arguments. Offline Alembic output hides the password.
- Settings dumps and validation errors must not include secret inputs. Read a secret only through its `SecretStr` accessor, and do not place that value in a message.
- Do not overwrite `backend/.env`. Do not add its values to tests, docs, or commits. Tests use fake credentials only.

## Hackathon disclosure

Follow the official Zyrelyx Global AI Hackathon rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules

- Build core application code, agent and orchestration logic, prompts, and creative assets during the submission window, which ends December 31, 2026.
- Open-source libraries, frameworks, public APIs, pre-trained foundation models, and starter templates are allowed only when they are credited in this repository and in the Devpost submission.
- Record third-party components in `README.md` as they are introduced.
- Do not fabricate benchmarks, metrics, or demo results.
- Keep a clear line between planned design and working software.
- AI coding assistance may be used. Disclose it in the repository. Do not list an AI tool as a Git author or co-author.

## Technology stack

- Backend: Python 3.12, FastAPI. The health API, financial workflow API, worker, and Pytest suite are in place.
- Frontend: Next.js 16, TypeScript, Tailwind CSS, and shadcn/ui. The public site, authentication screens, and workspace dashboard exist. Signed-in browser workflows are not fully verified. See `docs/frontend.md`.
- Database: PostgreSQL through Supabase. Profile, workspace, and financial tables are migrated. The pooler role bypasses Row Level Security, so account and financial routes filter by the verified user id.
- Identity: Supabase Auth. Screens, cookie sessions, and backend token verification exist. Live inbox, OAuth consent completion, and several production authentication flows are not verified. See the authentication requirements below.
- Primary AI provider: Google Gemini. The client exists. A full live benchmark has not been run. The worker stays on the local provider unless `LEDGERGUARD_LIVE_GEMINI=1`.
- Orchestration: a custom Python state machine with a PostgreSQL job queue and checkpoints. No second framework.
- Testing: Pytest, configured for the backend.
- Version control: Git and GitHub.

Do not add a second orchestration framework, a second primary model provider, or an alternate application stack unless the owner explicitly asks. Install backend dependencies into `backend/.venv` only. Do not install them into the Conda base environment.

## How to work in this repository

- Read `README.md`, `docs/architecture.md`, and `docs/roadmap.md` before implementing a milestone.
- Keep documentation aligned with the code. When a feature lands, update the status language in the same change.
- Prefer small, reviewable changes that match the current milestone.
- Do not start the next development milestone until Jeet Varaiya explicitly instructs you to do so.
- Do not connect to Supabase or call Gemini unless the active milestone says to.

## Development workflow

Every later phase follows this order:

1. Read the existing implementation and the phase requirements before changing code.
2. Implement the required functionality.
3. Automatically test the new functionality.
4. Run the relevant existing regression tests.
5. Investigate and fix failures before asking for a manual pass.
6. Rerun the tests after each fix.
7. Update the docs and `docs/testing-status.md` in the same change.
8. Commit and push with the existing Git identity. Do not add an AI co-author.
9. Report what was verified automatically, what was verified against the real providers, and what is still open.

Do not ask for a manual check of an individual feature when an automated test can cover it. Use Playwright for later frontend work, including dashboards, uploads, reconciliation, agent activity, review queues, resilience views, benchmarks, and audit logs. Leave manual verification for the final pass, and for steps that need a real inbox, provider consent, CAPTCHA, or production DNS.

A critical failure in authentication, security, foundational behavior, or financial integrity stays in the current phase until it is fixed or explicitly recorded as blocked. A non-blocking item that needs a person outside the app can be documented and left for the final pass.

Mocked browser tests do not prove that Supabase, Brevo, Google, or GitHub accepted a real request. `docs/testing-status.md` must keep those statuses separate. Never mark an unverified feature as fully verified.

## Authentication requirements

Supabase Auth is the identity provider. Do not build a separate password store or custom authentication system. The design lives in `docs/authentication.md`. The screens, cookie session, and backend token checks exist. Live inbox, OAuth consent, and production redirects are not fully verified.

- Email and password registration and login.
- Google OAuth and GitHub OAuth registration and login, working on localhost and on the deployed production website.
- Email verification, resend verification email, forgot password, recovery email, and secure password reset.
- Change password for eligible authenticated users.
- Persistent sessions, automatic refresh, and logout.
- Protected frontend routes, backend authentication, and backend authorization.
- User profile management.
- Clear handling of expired sessions, invalid recovery links, cancelled OAuth flows, and authentication errors.
- Strict isolation of each user's financial data.
- Server-side verification of Supabase access tokens, including signature, issuer, audience, and expiration, using the project's signing configuration.
- Do not trust user ids supplied by clients for authorization. Use the verified token subject.
- Plan for PostgreSQL Row Level Security and explicit backend ownership checks.
- If the backend uses privileged database credentials that bypass Row Level Security, enforce authorization independently in the backend.
- Never store plaintext passwords or expose privileged Supabase credentials to the frontend.
- Authentication buttons without a working flow are not acceptable.
- Before final submission, authentication must be tested end to end on localhost and on production.

Protected financial routes exist because Phase 12 was explicitly authorized. They still verify the Supabase access token and the workspace owner. That authorization is not a completed live authentication proof. Do not weaken token checks to finish the open inbox, OAuth, isolation, or production items.

## Current milestone

Authentication screens, session cookies, backend token checks, password visibility, and Playwright coverage are in place. Password sign-in posts the session to a same-origin route that sets the cookie after Supabase accepts it. Chromium and WebKit tests cover that cookie and still reject a fake token. A real Safari sign-in reached `/account`, showed the registered email, and stayed there after refresh. Backend profile save, workspace access, user isolation, logout-then-deny, Google, GitHub, recovery, and production are not fully verified. Phase 6 adds the synthetic dataset generator in `eval/generator/` and one small sample in `eval/datasets/v1`. Phase 7 adds the evaluation harness in `eval/harness/` and reference runs of an abstaining adapter and an exact-match adapter. Phase 8 adds the in-memory deterministic matcher in `backend/app/matching/` and the `deterministic` harness adapter. Phase 9 adds the in-memory investigator, verifier, and coordinator in `backend/app/agents/`, `backend/app/orchestrator/`, `backend/app/llm_client/`, and `backend/app/tools/`. One live Gemini smoke call and a 10-record comparison have succeeded on `gemini-3.5-flash`. A full live benchmark has not. Phase 10 adds the in-memory integrity gate in `backend/app/integrity/`. It can authorize an explicit partial and it rejects a shortfall that lacks that evidence. Phase 11 adds in-process retries, a process-local circuit breaker, an optional second provider, deterministic fallback, and file checkpoints in `backend/app/resilience/` and `eval/chaos/`. The integrity gate stays mandatory. Phase 12 adds persistent financial datasets, CSV and JSON ingestion, reconciliation runs, a PostgreSQL worker, durable model-attempt reservations, human review, append-only audit events, and authenticated execution-event streaming. Alembic `0005_native_currency` is applied to the configured Supabase database. Native ingestion accepts USD, INR, EUR, GBP, AED, SGD, CAD, and AUD. Amounts are not converted. The free Render and Vercel hosts are deployed. A signed-in production session completed synthetic reconciliation and a supported human approval, then completed native INR and EUR synthetic workflows. Live inbox, OAuth consent completion, password reset, password change, logout-then-deny, and two-user production isolation remain open. Production live Gemini runs used `gemini-3.6-flash` on small synthetic sets and did not show an accuracy improvement. Phase 13 adds the public landing page and the workspace in `frontend/`. `/dev/preview` is development-only. Hackathon submission materials remain owner-led.
