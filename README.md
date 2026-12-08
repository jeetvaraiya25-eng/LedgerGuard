# LedgerGuard

LedgerGuard is a solo project by Jeet Varaiya for the [Zyrelyx Global AI Hackathon 2026](https://zyrelyx-global-ai-hackathon.devpost.com/). It is the foundation of an autonomous multi-agent platform for reconciling bank statements, accounting ledgers, and invoices.

The repository currently contains the project layout, design notes, and environment placeholders. No reconciliation engine, API, user interface, database, or model integration is implemented yet.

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

Every step above is a design goal. None of it runs in this repository yet.

## Specialized multi-agent architecture

The planned runtime is a set of narrow components coordinated by a custom Python state machine. The model is one component, not the system of record.

| Component | Planned responsibility | Location |
| --- | --- | --- |
| Intake | Accept source files and normalize them into canonical records | `backend/app/schemas/`, `backend/app/database/` |
| Deterministic matcher | Link records with explicit rules: amount, date window, reference, counterparty, currency | `backend/app/matching/` |
| Discrepancy investigator | Ask Gemini to explain unmatched items and propose a link or an exception, with citations | `backend/app/agents/`, `backend/app/llm_client/` |
| Independent verifier | Re-check a proposal without treating the investigator's prose as evidence | `backend/app/agents/` |
| Integrity checker | Enforce accounting invariants and reject results that break them | `backend/app/integrity/` |
| Human review gate | Hold items that need a person before any non-deterministic adjustment is accepted | `backend/app/routes/`, `frontend/` |
| Orchestrator | Move each reconciliation through named states, including failure and recovery | `backend/app/orchestrator/` |
| Workers | Run longer matching, investigation, and evaluation jobs outside the request cycle | `backend/app/workers/` |
| Tools | Give agents bounded access to records, search, and calculations | `backend/app/tools/` |
| Security | Hold authentication, authorization, and secret-handling boundaries | `backend/app/security/` |

The design notes in [docs/architecture.md](docs/architecture.md) describe how these pieces are intended to interact. The directories exist so that later milestones have a place to put the code. They do not contain implementations.

## Independent financial verification

The investigator and the verifier are planned as separate roles.

The investigator may propose why two records belong together, or why they do not. The verifier's job is to accept or reject that proposal by checking the underlying rows: amounts, signs, currencies, dates, document identifiers, and whether the link has already been used. The verifier is not supposed to inherit the investigator's explanation as proof.

A failed integrity check stops the item even if both agents agree. Disagreement between investigator and verifier, or any proposal that changes the books beyond a deterministic rule, is planned to wait for human review. No automatic posting path exists, and none is implemented.

## Chaos engineering and failure recovery

Reconciliation software fails in ordinary ways: a truncated export, a duplicate upload, a Gemini timeout, a verifier that contradicts the investigator, or a worker that stops halfway through a batch. LedgerGuard's plan is to treat those as first-class cases.

The orchestrator is intended to persist the current state of each run, retry transient model and database failures with backoff, and route items it cannot safely finish into an exception state. Recovery should resume from the last committed state rather than repeat a completed match. Chaos tests, once written, will inject these faults in Pytest and assert the resulting state. No chaos tests exist yet.

## Ground-truth evaluation and benchmarking

Later evaluation is planned around labelled datasets in `eval/datasets/` and recorded baselines in `eval/baselines/`. A useful case will include the source rows, the expected links, and the expected exceptions. The harness should report match quality, exception quality, and how often the verifier or the integrity checks catch a bad proposal.

This repository has no datasets, no baselines, and no scores. Hackathon rules prohibit fabricated benchmarks. Numbers will be added only after a real run against data that is safe to publish.

## Planned technology stack

| Layer | Choice | Status |
| --- | --- | --- |
| Backend | Python, FastAPI | Not initialized |
| Frontend | Next.js, TypeScript, Tailwind CSS | Not initialized |
| Database | PostgreSQL through Supabase | Not connected |
| Primary model | Google Gemini | Not connected |
| Orchestration | Custom Python state machine | Not implemented |
| Tests | Pytest | Not configured |
| Version control | Git and GitHub | In use |

Dependencies are intentionally not installed in the foundation milestone.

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
│   │   ├── security/
│   │   └── workers/
│   ├── tests/
│   └── .env.example
├── frontend/
├── eval/
│   ├── datasets/
│   └── baselines/
├── docs/
│   ├── architecture.md
│   ├── roadmap.md
│   ├── api-contract.md
│   └── setup.md
├── AGENTS.md
├── .gitignore
└── README.md
```

Empty directories contain a `.gitkeep` file so Git tracks them.

## Current development status

Implemented in this milestone:

- Git repository on `main`, published to GitHub.
- Directory layout for the backend, frontend, evaluation sets, and docs.
- Project overview and development rules in `AGENTS.md`.
- Design notes, a roadmap, and labelled placeholders for the API and local setup.
- `.gitignore` coverage for environments, build outputs, secrets, and private financial files.
- Placeholder environment variable names in `backend/.env.example`.

Not implemented:

- FastAPI application and HTTP endpoints.
- Next.js application.
- Dependency installation.
- Supabase or any other database connection.
- Gemini client, prompts, and agents.
- Deterministic matching, integrity checks, and the state machine.
- Human-review interface.
- Chaos tests and the evaluation harness.
- Deployment, demo video, and Devpost submission.

The milestone sequence is in [docs/roadmap.md](docs/roadmap.md). The next milestone starts only when the owner explicitly asks for it.

## Documentation

- [Architecture](docs/architecture.md) — planned system design.
- [Roadmap](docs/roadmap.md) — milestone sequence and status.
- [API contract](docs/api-contract.md) — placeholder. No API is implemented.
- [Setup](docs/setup.md) — placeholder. The apps are not installable yet.
- [AGENTS.md](AGENTS.md) — ownership, Git, security, and hackathon rules for contributors and coding agents.

## Hackathon disclosure

- Owner and sole participant: Jeet Varaiya ([jeetvaraiya25-eng](https://github.com/jeetvaraiya25-eng)).
- Event: Zyrelyx Global AI Hackathon 2026. Official rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules
- Submission window: through December 31, 2026.
- This foundation was prepared with AI coding assistance in Cursor. No AI tool is a Git author or co-author.
- No pre-existing application code, starter template, or third-party library has been added. The planned stack will be credited here when it is introduced.
- No benchmarks, test results, or demo claims are made.
- Jeet Varaiya retains ownership of the project. A license file has not been added yet.

## Security note

`backend/.env.example` lists names only: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY`, and `CORS_ORIGINS`. Do not commit filled-in environment files, API keys, or real financial documents.
