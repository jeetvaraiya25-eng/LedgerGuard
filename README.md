<div align="center">

<img src="frontend/public/ledgerguard-mono-v2.png" alt="LedgerGuard logo" width="72" />

# LedgerGuard

**Evidence-first reconciliation of bank statements, accounting ledgers and invoices.**
Rules match what they can prove. AI investigates only what is left. A deterministic integrity gate decides what can be authorized.

[Demo video](https://youtu.be/_RnRivdeqBM) · [Pitch deck](https://drive.google.com/file/d/1AvtFaW5mi62hbFXM1YLph5oMnItgQ3GV/view) · [Live application](https://ledgerguard-snowy.vercel.app) · [API docs](https://ledgerguard-api-6sp4.onrender.com/docs) · [Documentation](#documentation) · [Benchmark](#benchmark)

![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs) ![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?logo=postgresql&logoColor=white) ![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white)

<img src="docs/images/landing.webp" alt="LedgerGuard landing page" width="900" />

</div>

LedgerGuard is a solo project by Jeet Varaiya for the [Zyrelyx Global AI Hackathon 2026](https://zyrelyx-global-ai-hackathon.devpost.com/). It records internal reconciliation decisions. It does not move money or send payments.

## Contents

- [Demo video and pitch deck](#demo-video-and-pitch-deck)
- [The problem](#the-problem)
- [How LedgerGuard works](#how-ledgerguard-works)
- [Architecture](#architecture)
- [Financial integrity](#financial-integrity)
- [Native multi-currency support](#native-multi-currency-support)
- [Human review](#human-review)
- [Resilience](#resilience)
- [Application](#application)
- [Benchmark](#benchmark)
- [Production evidence](#production-evidence)
- [Getting started](#getting-started)
- [Testing and evaluation](#testing-and-evaluation)
- [Deployment](#deployment)
- [Security and privacy](#security-and-privacy)
- [Repository structure](#repository-structure)
- [Limitations](#limitations)
- [Future work](#future-work)
- [Documentation](#documentation)
- [Author, disclosure and credits](#author-disclosure-and-credits)

## Demo video and pitch deck

[![Watch the LedgerGuard demo video on YouTube (4:55)](docs/media/ledgerguard-demo-thumbnail.jpg)](https://youtu.be/_RnRivdeqBM)

**[Watch the demo on YouTube (4:55)](https://youtu.be/_RnRivdeqBM)** · [MP4 copy in this repository](docs/media/ledgerguard-demo.mp4) · [Subtitles (SRT)](docs/media/ledgerguard-demo.srt)

**[View the pitch deck (PDF, Google Drive)](https://drive.google.com/file/d/1AvtFaW5mi62hbFXM1YLph5oMnItgQ3GV/view)**: the problem, the architecture, the integrity gate, multi-currency support, resilience, the benchmark and the evidence, in 19 slides plus a references appendix.

The video walks through the problem, the live app on synthetic data, the multi-agent architecture and the recorded production AI run, the integrity gate, human review, the eight currencies, resilience and the synthetic benchmark. Footage of the live app is labelled as such. Diagrams are labelled as explanatory animations, and Resilience Lab footage is labelled as simulated.

## The problem

Closing the books means proving that three sets of records agree. A **bank statement** shows what cash moved. The **ledger** shows what the books recorded. **Invoices** show what was billed. They were never produced together, so they use different references, dates and levels of detail.

One payment can settle several invoices. Several payments can settle one invoice. A payment can arrive short, or twice. A reference can be misspelled. The obvious matches are easy; the expensive part is every exception: deciding whether a difference is a timing gap, a missing document, a short payment or a real break in the books.

Handing that judgement to a language model alone is risky. Two records with the same amount are not proof that they belong together, and a confident explanation is not evidence. LedgerGuard is built around that boundary.

## How LedgerGuard works

> AI when necessary. Algorithms when sufficient. Financial integrity always.

1. **Ingest and validate.** CSV or JSON bank, ledger and invoice files are parsed into integer minor units, checked for currency, direction, dates and precision, and rejected before anything is stored if they are invalid.
2. **Match deterministically.** Rules handle exact references, small date gaps, fuzzy counterparty names (RapidFuzz with a score margin), splits, multi-ledger batches, explicit partial payments and duplicate rows. These stages make no model calls.
3. **Investigate selectively.** Only cases the rules cannot settle go to the **Investigator** (Google Gemini). It works inside a budget and can call case-scoped tools: read a record, list candidates, search references, compare names and dates, sum amounts, check remaining balances, validate an allocation.
4. **Verify separately.** A **Verifier** reviews the proposal against the source records. It does not treat the Investigator's explanation as evidence.
5. **Authorize only through the integrity gate.** The deterministic **Financial Integrity Engine** recomputes every check from the source rows. Neither agent can write an authorized allocation.
6. **Escalate the rest.** Anything unsupported, ambiguous or failed goes to the **review queue** for a person.
7. **Record everything.** Runs, decisions, reviews and audit events are stored, and each run has a timeline of execution events.

Straightforward cases go from step 2 straight to step 5 without touching either agent.

## Architecture

```mermaid
flowchart LR
  U[Browser<br/>Next.js on Vercel] -->|Supabase access token| API[FastAPI on Render]
  U -->|sign in| AUTH[Supabase Auth]
  API -->|verify token| AUTH
  API --> DB[(PostgreSQL<br/>Supabase)]
  API -->|queue job| Q[Run queue in PostgreSQL]
  Q --> W[Reconciliation worker]

  subgraph Worker pipeline
    W --> N[Normalize and validate]
    N --> M[Deterministic matcher]
    M -->|resolved by rules| G
    M -->|unresolved cases| I[Investigator agent]
    I -->|case-scoped tools| T[Financial tools]
    I --> V[Verifier agent]
    V -->|proposal only| G{Financial Integrity Engine}
    G -->|all checks pass| A[Authorized allocation]
    G -->|unsupported or failed| H[Human review queue]
  end

  I -.-> LLM[Google Gemini]
  V -.-> LLM
  H -->|decision re-checked by the gate| G
  A --> DB
  H --> DB
  W --> E[Audit events and execution timeline]
  E --> DB
```

Only the integrity engine can produce an authorized allocation. Agent output, and a reviewer's approval, are proposals that must pass the same checks.

| Component | Location |
| --- | --- |
| Ingestion and financial persistence | `backend/app/finance/` |
| Deterministic matcher | `backend/app/matching/` |
| Investigator, Verifier, coordinator | `backend/app/agents/` |
| Case-scoped financial tools | `backend/app/tools/finance.py` |
| Gemini client and budgets | `backend/app/llm_client/` |
| Financial Integrity Engine | `backend/app/integrity/` |
| Run state machine and checkpoints | `backend/app/orchestrator/` |
| Retries, circuit breaker, fallback | `backend/app/resilience/` |
| Worker and job queue | `backend/app/workers/` |
| Token verification and ownership | `backend/app/security/` |

## Financial integrity

The gate recomputes these checks from the supplied source rows ([docs/integrity.md](docs/integrity.md)):

| Check | What it enforces |
| --- | --- |
| Source records | Every cited record exists in the dataset. A stored raw-row hash must still match. |
| Exact arithmetic | Allocations are summed in integer minor units. Bank, ledger and invoice totals must be equal. No floating point. |
| Currency | One currency per allocation. Cross-currency settlement is rejected. |
| Direction | Cash-in and cash-out directions must fit the pattern, by an explicit rule rather than the matcher's word. |
| Allocation limits | No record used twice, and no amount above what is left on the source row. Duplicate source rows are never authorized. |
| Evidence pattern | Reference, counterparty and date evidence must fit a full settlement, split, batch or explicit partial, with no equally good free competitor. |

A proposal is authorized automatically only when every check passes and one evidence pattern matches. Every source record in a run is accounted for as authorized, in review or unmatched.

The Overview keeps these amounts separate ([docs/financial-metrics.md](docs/financial-metrics.md)):

- **Authorized settlement:** invoice amounts authorized on each dataset's latest completed run, counted once.
- **Outstanding:** confirmed unpaid balances after an authorized partial settlement.
- **Discrepancies:** recorded amount differences.
- **Unresolved exposure:** money in cases still waiting for a decision. It is not a confirmed loss and is not added to outstanding.

## Native multi-currency support

Eight currencies are supported, all with two decimal places:

| Code | Currency | Shown as |
| --- | --- | --- |
| USD | US Dollar | `$1,250.50` |
| INR | Indian Rupee | `₹12,50,000.50` (Indian grouping) |
| EUR | Euro | `€1,250.50` |
| GBP | British Pound | `£1,250.50` |
| AED | UAE Dirham | `د.إ1,250.50` |
| SGD | Singapore Dollar | `S$1,250.50 SGD` |
| CAD | Canadian Dollar | `CA$1,250.50 CAD` |
| AUD | Australian Dollar | `A$1,250.50 AUD` |

The three non-US dollar currencies carry their code so they cannot be confused with USD.

- **Each workspace has one authoritative currency**, set when it is created. Uploaded rows must match it; a row without a currency takes the workspace currency. Mixed or unsupported currencies, and amounts with more than two decimals, are rejected at ingestion.
- **The default currency in Settings applies to new workspaces only.** Changing it does not relabel or convert existing records, runs, reviews or balances. To work in another currency, create a workspace in that currency.
- **No exchange rates.** LedgerGuard never converts amounts and never adds totals across currencies.
- **Backward compatible.** Migration `0005_native_currency` gave existing records and workspaces a USD default, so older runs keep their original meaning.

## Human review

The review queue holds every case the gate did not authorize. Each case shows the cited records, candidates, discrepancy, observed shortfall, unresolved exposure, and the Verifier and integrity results. A reviewer can:

- **Approve**, optionally with a partial allocation. The approval is re-checked by the integrity gate, so a person cannot authorize an over-allocation, a duplicate allocation or a cross-currency settlement.
- **Reject**, **request investigation**, or **leave unresolved**, with a comment.

Approval records a decision; it does not send money. Only reviews on a dataset's latest completed run can be decided. When a fresh run completes, earlier reviews keep their status and become read-only under the Superseded filter; they are never silently approved or rejected. See [docs/review-workflow.md](docs/review-workflow.md).

<img src="docs/images/review-queue.webp" alt="Review queue with an unsupported partial payment in INR" width="900" />

## Resilience

Model services fail in ordinary ways: timeouts, rate limits, outages, malformed output. The worker handles them without risking the books ([docs/resilience.md](docs/resilience.md)):

- **Bounded retries** with exponential backoff and jitter.
- **Circuit breaker** that stops calling a failing provider.
- **Configurable fallback** to a secondary model or provider, then **deterministic-only** processing.
- **Checkpoints**: an interrupted run resumes from the last valid state, and restored allocations go through the integrity gate again.
- **Idempotency**: retrying a run request with the same id does not create a second run.
- **Budgets**: per-run model call, tool call and time limits, plus per-user and global caps.

The fault scenarios in the Resilience Lab and `eval/chaos` use a **simulated** provider ([docs/chaos-lab.md](docs/chaos-lab.md)). Chaos experiments are disabled in production. Recorded production evidence includes a real Gemini timeout that was retried and later cases that stopped at the investigation-time budget; live failover to a second provider has not been demonstrated.

## Application

| Page | Purpose |
| --- | --- |
| Overview | Settled, outstanding, discrepancy and exposure amounts with calculation notes; record and review counts; decision breakdown |
| New reconciliation | Upload bank, ledger and invoice files or use sample data; set the model call limit (0 for rules only) |
| Reconciliations | Run history and detail: source records, decisions, investigations, integrity results, reviews, timeline; start a fresh run |
| Review queue | Open and decided reviews, evidence and decisions |
| AI agents | Recorded Investigator and Verifier activity, calls and token counts |
| Resilience Lab | Simulated fault scenarios and recovery traces (disabled on the free host) |
| Benchmarks | The committed synthetic benchmark |
| Audit logs | Append-only record of runs, decisions and reviews |
| Settings | Profile, default currency, workspaces, sign out |

Also included: email and password sign-up and sign-in, Google and GitHub sign-in, password recovery, workspace creation and switching, and light and dark themes in the application. The public landing page uses one light appearance.

<img src="docs/images/overview.webp" alt="Overview of a synthetic INR workspace" width="900" />

<img src="docs/images/runs.webp" alt="Reconciliation detail of a rules-only run" width="900" />

## Benchmark

Committed synthetic development set `eval/datasets/v1`: **100 records, 25 scenarios**, with expected outcomes kept in a separate labels file. Measured with the evaluation harness, no model calls ([docs/matching.md](docs/matching.md)):

| Metric | Exact-match reference | LedgerGuard deterministic engine |
| --- | --- | --- |
| Scenario correctness | 4/25 (16%) | **22/25 (88%)** |
| Allocation precision | 21/21 | **76/76 (100%)** |
| Allocation recall | 21/79 | **76/79 (96.2%)** |
| Wrongful automatic resolutions | 0/25 | **0/25** |
| Integrity violations | 0 | **0** |
| Unaccounted records | 0/100 | **0/100** |

The **72-point gain** in scenario correctness comes from the deterministic engine, not from the AI agents. Small recorded live Gemini comparisons did not show an accuracy improvement over the deterministic baseline. These are synthetic development measurements, not real-world or customer results.

## Production evidence

All production data is synthetic. Recorded in [docs/testing-status.md](docs/testing-status.md):

| Workspace | Recorded outcome |
| --- | --- |
| USD (Phase 1) | 28 records; four automatic settlements totalling `$275.00`; `$60.00` discrepancy; `$185.00` unresolved exposure; four reviews open |
| USD live AI run | Gemini Investigator and Verifier ran on the ambiguous case; one call timed out and was retried; the Verifier returned insufficient evidence and the case stayed in review |
| INR | Exact, split and batched settlements authorized; a supported partial approval left `₹6,000.00` confirmed outstanding; USD, JPY and three-decimal uploads rejected |
| EUR | Exact settlement of `€1,250.50`; nothing outstanding, no discrepancy, no open review |

GBP, AED, SGD, CAD and AUD are covered by automated tests and local checks, not by recorded production runs. A signed-in Chromium check of every application page on 25 December 2026 found no layout or rendering faults; Safari still needs a check.

## Getting started

Prerequisites: Python 3.12, Node.js 24, PostgreSQL 16 (for the database tests), and a Supabase project for authentication.

```bash
git clone https://github.com/jeetvaraiya25-eng/LedgerGuard.git
cd LedgerGuard
```

**Backend**

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env    # set DATABASE_URL and SUPABASE_URL; GEMINI_API_KEY is optional
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run the worker in a second terminal with `python -m app.workers` (or `--once`). Without `GEMINI_API_KEY` and `LEDGERGUARD_LIVE_GEMINI=1`, runs stay deterministic. Full steps: [docs/setup.md](docs/setup.md).

**Frontend**

```bash
cd frontend
npm ci
cp .env.example .env.local    # set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
npm run dev
```

Open http://localhost:3000 (use `localhost` so the origin matches the API CORS list). Never commit `.env` or `.env.local`.

## Testing and evaluation

| What | Command |
| --- | --- |
| Backend tests, including integrity, currency and PostgreSQL tests | `cd backend && pytest` |
| Frontend unit tests | `cd frontend && npm test` |
| Type check, lint, build | `npm run typecheck && npm run lint && npm run build` |
| Browser tests | `npm run test:e2e` and `npm run test:dashboard` |
| Deterministic benchmark | `backend/.venv/bin/python -m eval.harness run --dataset eval/datasets/v1 --adapter deterministic --output /tmp/lg-det` |
| Simulated fault scenarios | `backend/.venv/bin/python -m eval.chaos list` |

The test suites make no live model calls; one live Gemini smoke test is skipped unless a key is set. Latest results are in [docs/testing-status.md](docs/testing-status.md).

## Deployment

| Part | Host |
| --- | --- |
| Frontend | Vercel, deployed from `main` |
| API and worker | Render Free; the worker runs as a thread in the API process |
| Database and authentication | Supabase (PostgreSQL and Supabase Auth) |

Free-tier limits ([docs/free-deployment.md](docs/free-deployment.md)): the API sleeps after 15 minutes idle and can take about a minute to wake (the app keeps retrying while it does); 1,000 records per dataset; one active run per user; five queued runs; at most 8 model calls per run and application caps of 20 per user and 40 overall; chaos experiments off.

## Security and privacy

- Supabase Auth issues sessions. The API verifies the access token and checks workspace ownership from the token's user on every financial route. The worker takes the workspace from the stored job, never from a client.
- Row-level security is forced on the financial tables: signed-in clients can only read their own workspace rows and cannot write financial rows directly.
- Uploads are validated before storage. Errors are returned without stack traces or credentials, and logs redact secrets.
- Financial authorization is enforced in the backend; the frontend cannot bypass the integrity gate.
- Usage limits cap records, queued runs and model calls.
- `.env.example` files hold no values. The browser receives only the Supabase publishable key.

LedgerGuard has no security certification or regulatory compliance claim.

## Repository structure

```text
LedgerGuard/
├── backend/
│   ├── app/            # FastAPI app: finance, matching, agents, tools, integrity,
│   │                   # orchestrator, resilience, workers, security, routes
│   ├── alembic/        # Database migrations 0001–0005
│   ├── samples/        # Small sample bank, ledger and invoice files
│   └── tests/          # Pytest suite
├── frontend/
│   ├── app/            # Next.js routes: landing, auth, /app workspace
│   ├── components/     # Landing, dashboard, review, audit and auth components
│   ├── lib/            # API client, formatters, currency, fixtures
│   ├── e2e/            # Playwright site tests
│   ├── dashboard-tests/# Playwright workspace tests
│   └── scripts/        # Offline sculpture render script for the landing page
├── eval/
│   ├── datasets/       # Synthetic v1 benchmark and Phase 1 dataset
│   ├── generator/      # Synthetic dataset generator
│   ├── harness/        # Grader and adapters
│   ├── baselines/      # Exact-match and abstain reference runs
│   ├── fixtures/       # AI evaluation fixtures
│   └── chaos/          # Simulated fault scenarios
├── docs/               # Design, API, testing and deployment notes
└── AGENTS.md           # Project rules
```

## Limitations

- No payment execution and no foreign exchange conversion.
- Eight currencies, two decimal places each.
- 1,000 records per dataset on the free deployment; larger sets were not measured.
- Live AI evaluation covers small synthetic runs only, with no measured accuracy gain and no demonstrated live tool use or secondary-provider failover.
- Free hosting: cold starts, one small instance, chaos lab off.
- Not yet recorded on production: inbox-delivered confirmation and recovery emails, Google and GitHub consent completion, and two-user isolation through the browser. Safari rendering of the signed-in app needs a check.

## Future work

- A larger, independently labelled benchmark and a live AI comparison at that size.
- Measured token use with caching, selective verification and model routing.
- Optional exchange-rate support that keeps original amounts.
- Dedicated worker hosting and larger datasets.
- Accounting-system and bank-feed connectors.

## Documentation

[Architecture](docs/architecture.md) · [API contract](docs/api-contract.md) · [Matching](docs/matching.md) · [Agents](docs/agents.md) · [Integrity](docs/integrity.md) · [Financial metrics](docs/financial-metrics.md) · [Financial ingestion](docs/financial-ingestion.md) · [Review workflow](docs/review-workflow.md) · [Audit logs](docs/audit-logs.md) · [Resilience](docs/resilience.md) · [Chaos lab](docs/chaos-lab.md) · [Evaluation](docs/evaluation.md) · [Datasets](docs/datasets.md) · [Database](docs/database.md) · [Workers](docs/workers.md) · [Authentication](docs/authentication.md) · [Frontend](docs/frontend.md) · [Free deployment](docs/free-deployment.md) · [Setup](docs/setup.md) · [Testing status](docs/testing-status.md) · [Roadmap](docs/roadmap.md)

## Author, disclosure and credits

- **Author and sole participant:** Jeet Varaiya ([jeetvaraiya25-eng](https://github.com/jeetvaraiya25-eng)). Jeet Varaiya retains ownership. A license file has not been added yet.
- **Event:** Zyrelyx Global AI Hackathon 2026. Official rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules
- **AI assistance:** AI coding assistance in Cursor was used for the foundation, backend, frontend, authentication, tests, dataset generator, evaluation harness, matcher, investigation runtime, integrity gate, resilience layer, financial workflow, dashboard, deployment and production verification. OpenAI Codex assisted with the [landing page audit](docs/landing-audit.md), accessibility, animation, image loading and browser tests. Claude Code was used for the landing page redesign, the sculpture render script, a pre-submission audit and its fixes, this README, the demo video, the project gallery and the pitch deck. No AI tool is a Git author or co-author.
- **No pre-existing application code** or starter template was imported. The frontend was initialized with `create-next-app` and the shadcn CLI.
- **Frontend libraries** (pinned in `frontend/package-lock.json`): Next.js 16.5.1, React 19.3.1, Tailwind CSS 4.3.3, shadcn 4.24.1, Base UI, lucide-react, class-variance-authority, clsx, tailwind-merge, next-themes, Motion 15.0.2 (MIT), `@supabase/supabase-js`, `@supabase/ssr`, Playwright 1.65.2.
- **Backend libraries** (pinned in `backend/requirements.txt`): FastAPI 0.165.2, Uvicorn 0.56.0, Pydantic 2.14.4, Pydantic Settings 2.16.4, python-dotenv 1.2.4, SQLAlchemy 2.1.10, Alembic 1.20.1, psycopg 3.3.10, pandas 3.1.2, RapidFuzz 3.14.7, python-multipart 0.0.34, HTTPX 0.29.0, PyJWT 2.10.1, google-genai 3.8.0, Pytest 9.2.0.
- **Fonts:** Geist (application) and Inter Tight (landing), SIL Open Font License 1.1, via `next/font/google`.
- **Landing sculptures:** rendered offline with Blender 5.3.1 (`bpy`, GPL) from `frontend/scripts/sculptures/render_sculptures.py`; procedural and original, with no third-party models, textures or HDRIs. Blender is not shipped with the site.
- **Design inspiration:** the landing layout and motion were inspired by the "Synex AI Fintech Website" concept on Dribbble (dribbble.com/shots/27265126). No code, images or branding from it are used.
- **Sign-in design:** draws on [Mobbin](https://mobbin.com/explore/web/screens/login) and [shadcn login blocks](https://ui.shadcn.com/blocks/login). Provider buttons use the [Google](https://developers.google.com/identity/branding-guidelines) and [GitHub](https://brand.github.com/foundations/logo) marks.
- **Demo video:** narration uses the open-weight Kokoro-82M text-to-speech model (Apache-2.0), voice `af_heart`. It is a synthetic voice, not modelled on any real person. The background music was composed for the video, and the captions use Inter (SIL Open Font License 1.1). No stock footage or stock music is used.
- **Pitch deck:** diagrams are original, product images are screenshots of the live app with synthetic data, and competitor descriptions cite public vendor and third-party pages. Fonts are Inter and Inter Display (SIL Open Font License 1.1).
- **Data:** all datasets and production demo data are synthetic. Benchmark figures are synthetic development measurements, not product accuracy claims.
