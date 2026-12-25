# LedgerGuard

LedgerGuard is a solo project by Jeet Varaiya for the [Zyrelyx Global AI Hackathon 2026](https://zyrelyx-global-ai-hackathon.devpost.com/). It is the foundation of an autonomous multi-agent platform for reconciling bank statements, accounting ledgers, and invoices.

The repository contains the project layout, a FastAPI backend, a Next.js site with authentication screens and a workspace dashboard, profile and workspace storage, financial tables, a worker, a synthetic dataset generator, an evaluation harness, a deterministic matcher, an investigator and verifier, an integrity gate, and a human-review API. The dashboard calls the financial API. Production is deployed at `https://ledgerguard-snowy.vercel.app` and `https://ledgerguard-api-6sp4.onrender.com`. A signed-in production session completed synthetic upload, deterministic reconciliation, live Gemini investigation, and a financially supported human approval. The same session later completed native INR and EUR synthetic reconciliations. Live inbox delivery, OAuth consent, password recovery, and two-user production isolation are still open. Live Gemini checks have been run on small synthetic sets. Those runs did not show an accuracy improvement.

## The problem

Financial close still depends on people lining up three sets of records that were never produced together.

A bank statement says what cash moved. An accounting ledger says what the books recorded. Invoices say what a customer or supplier was billed. Those records use different identifiers, dates, currencies, and levels of detail. A single supplier payment can settle several invoices. A deposit can arrive net of fees. A ledger entry can post in a different period from the bank. Duplicates, reversals, and partial payments make one-to-one spreadsheet matching unreliable.

When the records disagree, the expensive work is not the obvious match. It is the exception: proving whether the difference is a timing gap, a missing document, a data-entry error, or a real break in the books. That investigation is slow, easy to document poorly, and hard to repeat. A second person often has to re-check the first person's conclusion before the close can move on. Teams also need a way to know whether an automated process still behaves when a file is incomplete, a model call fails, or two checks disagree.

## Proposed solution

LedgerGuard is designed to run that workflow as an explicit, reviewable pipeline.

1. Accept bank statements, ledger extracts, and invoices.
2. Normalize them into a common transaction representation.
3. Apply deterministic matching rules before any model is involved.
4. Send only the remaining discrepancies to an AI investigator that must cite source records.
5. Have a separate verifier check the proposal against the source records and the accounting constraints.
6. Run financial integrity checks that a narrative explanation cannot override.
7. Send unresolved or disputed items to a human reviewer.
8. Keep an audit trail of each state change, and test failure and recovery on purpose.
9. Score the system against labelled evaluation sets when those sets exist.

The pipeline now persists datasets, runs, decisions, reviews, and audit events. The generator, harness, and matcher still run without the API. A live model call runs only when a Gemini key is configured and, for the worker, when `LEDGERGUARD_LIVE_GEMINI=1`. Production live runs used `gemini-3.6-flash`. The code default remains `gemini-3.5-flash`. Ingestion accepts USD, INR, EUR, GBP, AED, SGD, CAD, and AUD. Each workspace has one native currency. Amounts are not converted. The key stays out of Git.

## Specialized multi-agent architecture

The planned runtime is a set of narrow components coordinated by a custom Python state machine. The model is one component, not the system of record.

| Component | Planned responsibility | Location |
| --- | --- | --- |
| Intake | Accept CSV and JSON source files and store canonical records | `backend/app/finance/`, `backend/app/database/` |
| Deterministic matcher | Link records with explicit rules: amount, date window, reference, counterparty, currency. The worker persists its decisions. | `backend/app/matching/` |
| Discrepancy investigator | Ask Gemini to explain unmatched items and propose a link or an exception, with citations | `backend/app/agents/`, `backend/app/llm_client/` |
| Independent verifier | Re-check a proposal without treating the investigator's prose as evidence | `backend/app/agents/` |
| Integrity checker | Enforce accounting invariants and reject results that break them | `backend/app/integrity/` |
| Human review gate | Hold items that need a person. The API and the review screen exist. | `backend/app/routes/finance.py`, `frontend/components/reviews/` |
| Orchestrator | Move each reconciliation through named states, including failure and recovery | `backend/app/orchestrator/` |
| Workers | Claim PostgreSQL jobs and run matching, investigation, and persistence outside the request | `backend/app/workers/` |
| Tools | Give agents bounded access to records, search, and calculations | `backend/app/tools/` |
| Security | Verify Supabase access tokens and scope profile and workspace routes to the token subject. Live inbox and OAuth consent checks are still manual. | `backend/app/security/`, [docs/authentication.md](docs/authentication.md) |

The design notes in [docs/architecture.md](docs/architecture.md) describe how these pieces interact. The matcher algorithm is in [docs/matching.md](docs/matching.md). Financial reporting amounts are in [docs/financial-metrics.md](docs/financial-metrics.md). Authentication behavior is in [docs/authentication.md](docs/authentication.md). The financial API contract is in [docs/api-contract.md](docs/api-contract.md).

## Independent financial verification

The investigator and the verifier are planned as separate roles.

The investigator may propose why two records belong together, or why they do not. The verifier's job is to accept or reject that proposal by checking the underlying rows: amounts, signs, currencies, dates, document identifiers, and whether the link has already been used. The verifier is not supposed to inherit the investigator's explanation as proof.

A failed integrity check stops the item even if both agents agree. Disagreement between investigator and verifier, or any proposal that changes the books beyond a deterministic rule, is planned to wait for human review. No automatic posting path exists, and none is implemented.

## Chaos engineering and failure recovery

Reconciliation software fails in ordinary ways: a truncated export, a duplicate upload, a Gemini timeout, a verifier that contradicts the investigator, or a worker that stops halfway through a batch. LedgerGuard's plan is to treat those as first-class cases.

The worker persists checkpoints and resumes from the last valid version. Restored allocations are sent through the integrity gate again. Chaos tests inject faults with a fake provider. A development experiment route stays disabled unless `CHAOS_EXPERIMENTS_ENABLED` is true. The Resilience Lab page calls that route and shows a disabled state when the API returns 404. A fake-provider result is not live independent-provider failover.

## Ground-truth evaluation and benchmarking

The generator in `eval/generator/` writes fictional bank, ledger, and invoice records under `eval/datasets/`, with expected settlements kept in a separate labels file. The schema and commands are in [docs/datasets.md](docs/datasets.md). One small sample is committed at `eval/datasets/v1`.

The harness in `eval/harness/` grades a prediction file against that sample. Metric definitions and commands are in [docs/evaluation.md](docs/evaluation.md). `eval/baselines/` holds reference runs of an abstaining adapter and a conservative exact-match adapter on the v1 sample. The production matcher is a separate `deterministic` adapter. Synthetic measurements are in [docs/matching.md](docs/matching.md). They are not a product accuracy claim. Hackathon rules prohibit fabricated benchmarks.

## Technology stack

| Layer | Choice | Status |
| --- | --- | --- |
| Backend | Python 3.12, FastAPI | Health API running locally |
| Frontend | Next.js, TypeScript, Tailwind CSS | Public site and authentication screens |
| Database | PostgreSQL through Supabase | Profile, workspace, and financial tables migrated |
| Identity | Supabase Auth | Local screens and token checks; live provider tests open |
| Primary model | Google Gemini through the Gen AI SDK, default `gemini-3.5-flash` | One live smoke call succeeded. Cost is unavailable. Phase 12 made no live call |
| Orchestration | Custom Python state machine and a PostgreSQL worker | Runs, checkpoints, and review decisions persist |
| Tests | Pytest | Backend suite and generator suite in place |
| Evaluation data | Synthetic generator, a local grader, and an in-memory matcher | Small v1 sample, reference baselines, and synthetic matcher measurements. No model |
| Version control | Git and GitHub | In use |

Backend dependencies are installed inside `backend/.venv`. That directory is not committed. SQLAlchemy, psycopg, and Alembic are used by the database. RapidFuzz is used by the deterministic matcher. `google-genai` is the Gemini client. pandas, HTTPX, and python-multipart are used by ingestion and the HTTP client.

## Directory structure

```text
LedgerGuard/
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── database/
│   │   ├── agents/
│   │   ├── orchestrator/
│   │   ├── matching/
│   │   ├── integrity/
│   │   ├── llm_client/
│   │   ├── tools/
│   │   ├── finance/
│   │   ├── resilience/
│   │   ├── security/
│   │   └── workers/
│   ├── samples/
│   ├── alembic/
│   ├── tests/
│   ├── .env.example
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
├── eval/
│   ├── datasets/
│   │   └── v1/
│   ├── generator/
│   ├── harness/
│   ├── chaos/
│   └── baselines/
├── docs/
│   ├── architecture.md
│   ├── authentication.md
│   ├── roadmap.md
│   ├── api-contract.md
│   └── setup.md
├── AGENTS.md
├── .gitignore
└── README.md
```

Python packages contain `__init__.py`. `eval/baselines/` holds the reference-adapter reports for the v1 sample. `backend/.venv` is local and gitignored.

## Current development status

Implemented:

- Git repository on `main`, published to GitHub.
- Directory layout for the backend, frontend, evaluation sets, and docs.
- Project rules in `AGENTS.md`, including the permanent Supabase Auth requirements.
- FastAPI application `LedgerGuard API` 0.1.0.
- `GET /health`, Swagger UI at `/docs`, and OpenAPI at `/openapi.json`.
- Environment configuration, structured logging, and JSON error responses.
- Pytest suite. Ordinary tests do not call external services. The hosted migration was applied separately.
- macOS setup steps in [docs/setup.md](docs/setup.md).
- `user_profiles` and `workspaces` tables, Alembic revision `0001_profiles_workspaces`, and Row Level Security policies.
- `GET /health/ready`, which checks `SELECT 1` and does not report authentication or Gemini. With the saved local database URL, the live endpoint returned HTTP 200.
- Credential redaction for logs, settings errors, and database failures. Automated tests use fake secrets.
- Next.js public site, design system, light and dark themes for the application, authentication screens, and a typed client for the health routes. The landing page has a redesigned hero with one fixed light appearance.
- Supabase email, Google, and GitHub sign-in screens, cookie sessions, password recovery pages, and backend access-token checks for `/me` and `/workspaces`.
- Synthetic dataset generator and the small `eval/datasets/v1` sample. See [docs/datasets.md](docs/datasets.md).
- Evaluation harness, prediction schema, and reference-adapter reports. See [docs/evaluation.md](docs/evaluation.md).
- In-memory deterministic matcher and the `deterministic` harness adapter. See [docs/matching.md](docs/matching.md).
- Investigator, verifier, coordinator, and `single_agent` / `multi_agent` adapters. See [docs/agents.md](docs/agents.md).
- Integrity gate. See [docs/integrity.md](docs/integrity.md).
- Retries, circuit breaker, deterministic fallback, and chaos experiments. See [docs/resilience.md](docs/resilience.md) and [docs/chaos-lab.md](docs/chaos-lab.md).
- Financial tables, CSV and JSON ingestion, a PostgreSQL worker, human review, audit events, and execution-event streaming. See [docs/database.md](docs/database.md) and [docs/api-contract.md](docs/api-contract.md).

Still open:

- Recorded live inbox confirmation, Google consent completion, GitHub consent completion, password reset, password change, and logout-then-deny on production.
- A full live benchmark. Small synthetic live runs completed. They did not demonstrate financial tool use or an accuracy improvement.
- A production chaos experiment. The production Resilience Lab reported that chaos experiments are not enabled.
- Demo video and Devpost submission.
The production site is deployed. See [docs/free-deployment.md](docs/free-deployment.md) and [docs/testing-status.md](docs/testing-status.md). The milestone sequence is in [docs/roadmap.md](docs/roadmap.md).

## Frontend quick start

Use Node.js 24 LTS. The machine default may be a newer Current release; this app was built with Node.js 24.23.0 and npm 11.21.3. From the repository root:

```bash
cd frontend
export PATH="/opt/homebrew/opt/node@24/bin:$PATH"
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000. Use `localhost`, not `127.0.0.1`, so the browser origin matches the API CORS allowlist. `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` are the checks. Do not commit `.env.local`.

## Backend quick start

The full macOS steps are in [docs/setup.md](docs/setup.md). From a clean checkout:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health: http://127.0.0.1:8000/health  
Readiness: http://127.0.0.1:8000/health/ready  
Swagger: http://127.0.0.1:8000/docs  
Tests: `pytest` from `backend/` with the virtual environment activated.  
Migrations, from `backend/`: `alembic upgrade head` and `alembic current`.

## Documentation

- [Architecture](docs/architecture.md) — running API and the remaining design.
- [Authentication](docs/authentication.md) — Supabase Auth design. Screens and token checks exist. Live inbox, OAuth consent, and several production auth flows are still open.
- [Database](docs/database.md) — financial tables, constraints, and migration status.
- [Financial ingestion](docs/financial-ingestion.md) — CSV and JSON upload format for the eight supported currencies.
- [Workers](docs/workers.md) — job queue, checkpoints, and measured local timings.
- [Free deployment](docs/free-deployment.md) — ₹0 Render and Vercel deployment and its limits.
- [Financial metrics](docs/financial-metrics.md) — outstanding, discrepancy, authorized settlement, and unknown amounts.
- [Review workflow](docs/review-workflow.md) — human decisions and integrity limits.
- [Audit logs](docs/audit-logs.md) — append-only audit events and the execution stream.
- [Datasets](docs/datasets.md) — synthetic generator, schema, and scenarios.
- [Evaluation](docs/evaluation.md) — prediction schema, metrics, and the harness CLI.
- [Matching](docs/matching.md) — deterministic matcher, evidence, and synthetic measurements.
- [Agents](docs/agents.md) — investigator, verifier, budgets, and fake-provider results.
- [Integrity](docs/integrity.md) — authorization gate, adversarial checks, and measured overhead.
- [Resilience](docs/resilience.md) — retries, failover, checkpoints, and fallback.
- [Chaos lab](docs/chaos-lab.md) — fake-provider fault scenarios and measured recovery.
- [Roadmap](docs/roadmap.md) — milestone sequence and status.
- [Frontend](docs/frontend.md) — routes, design system, API client, and the development preview.
- [API contract](docs/api-contract.md) — health, account, and financial routes used by the workspace.
- [Setup](docs/setup.md) — backend virtual environment, startup, and tests.
- [AGENTS.md](AGENTS.md) — ownership, Git, security, authentication, and hackathon rules.

## Hackathon disclosure

- Owner and sole participant: Jeet Varaiya ([jeetvaraiya25-eng](https://github.com/jeetvaraiya25-eng)).
- Event: Zyrelyx Global AI Hackathon 2026. Official rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules
- Submission window: through December 31, 2026.
- AI coding assistance in Cursor was used for the foundation, the backend, the frontend, authentication, the browser tests, the synthetic dataset generator, the evaluation harness, the deterministic matcher, the investigation runtime, the integrity gate, the resilience layer, the persistent financial workflow, the workspace dashboard, the free deployment, and the later production verification passes. No AI tool is a Git author or co-author.
- Frontend libraries, pinned through `frontend/package-lock.json`: Next.js 16.5.1, React 19.3.1, Tailwind CSS 4.3.3, shadcn 4.24.1, Base UI, lucide-react, class-variance-authority, clsx, tailwind-merge, next-themes, Motion 15.0.2 (MIT), `@supabase/supabase-js`, `@supabase/ssr`, and Playwright 1.65.2. The app was initialized with `create-next-app` and the shadcn CLI.
- Fonts: Geist for the application and Inter Tight for the landing page, both loaded through `next/font/google` under the SIL Open Font License 1.1.
- Landing sculptures: rendered offline with Blender 5.3.1 (the `bpy` Python module, GPL) from `frontend/scripts/sculptures/render_sculptures.py`. The geometry, materials, and lighting are procedural and original. No third-party models, textures, or HDRIs are used, and Blender is not part of the shipped site.
- Design inspiration: the layout and motion of the landing hero were inspired by the "Synex AI Fintech Website" concept shot on Dribbble (dribbble.com/shots/27265126). No code, images, or branding from that concept are used, and it is not credited on the public site.
- OpenAI Codex assisted with the [landing page audit](docs/landing-audit.md), accessibility, animation, image loading and browser regression tests.
- AI coding assistance in Claude Code was used for the landing hero redesign and the sculpture render script.
- Backend libraries, pinned in `backend/requirements.txt`: FastAPI 0.165.2, Uvicorn 0.56.0, Pydantic 2.14.4, Pydantic Settings 2.16.4, python-dotenv 1.2.4, SQLAlchemy 2.1.10, Alembic 1.20.1, psycopg 3.3.10, pandas 3.1.2, RapidFuzz 3.14.7, python-multipart 0.0.34, HTTPX 0.29.0, PyJWT 2.10.1, google-genai 3.8.0, and Pytest 9.2.0.
- No pre-existing application code or starter template was imported.
- Synthetic matcher measurements are recorded in [docs/matching.md](docs/matching.md) with their commands. They are not real-world financial accuracy. Test results belong in the development report for the commit that ran them, not as product metrics.
- Jeet Varaiya retains ownership of the project. A license file has not been added yet.

## Security note

`backend/.env.example` keeps credential values empty. Safe defaults are set for `APP_NAME`, `APP_VERSION`, `APP_ENV`, `LOG_LEVEL`, `CORS_ORIGINS`, and `FRONTEND_URL`. `SUPABASE_PUBLISHABLE_KEY` is the future client-safe key. `SUPABASE_KEY` is a legacy placeholder and must not hold a privileged secret. Do not commit filled-in environment files, API keys, or real financial documents.

### Sign-in design credits

The sign-in layout draws on [Mobbin](https://mobbin.com/explore/web/screens/login) and [shadcn login blocks](https://ui.shadcn.com/blocks/login). Provider buttons identify [Google](https://developers.google.com/identity/branding-guidelines) and [GitHub](https://brand.github.com/foundations/logo) using their respective marks.
