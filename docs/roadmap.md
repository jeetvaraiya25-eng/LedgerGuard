# LedgerGuard roadmap

**Status: planning document.** Milestone 0 is the current repository baseline. Later milestones are not started. Do not begin the next milestone until Jeet Varaiya explicitly asks for it.

Dates below are sequencing, not delivery commitments. The hackathon submission window ends December 31, 2026. Official rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules

## How to read status

| Status | Meaning |
| --- | --- |
| Baseline | The foundation files exist in the repository. |
| Not started | No code, configuration, or live service for this work. |
| Blocked on owner | Waiting for an explicit instruction before any work begins. |

## Milestone 0 — Project foundation

**Status: baseline.**

- Git repository on `main` with the GitHub remote for `jeetvaraiya25-eng/LedgerGuard`.
- Directory layout for backend, frontend, evaluation, and docs.
- `AGENTS.md`, `README.md`, architecture notes, this roadmap, and labelled API and setup placeholders.
- `.gitignore` and `backend/.env.example` with variable names and no credentials.

Exit criteria: a clean tree, documentation that separates plans from working software, and no application runtime.

## Milestone 1 — Backend skeleton

**Status: not started. Blocked on owner.**

- Python project metadata and a FastAPI application factory.
- Configuration loaded from environment variables.
- A health endpoint and a Pytest smoke test.
- Still no Supabase, Gemini, or reconciliation logic.

## Milestone 2 — Canonical records and storage

**Status: not started. Blocked on owner.**

- Schema for source documents and canonical financial records.
- PostgreSQL access through Supabase, with migrations.
- Idempotent intake for synthetic files.
- Tests that use synthetic rows only.

## Milestone 3 — Deterministic matching

**Status: not started. Blocked on owner.**

- Rule-based linker for exact, split, and duplicate cases.
- Persisted explanation of which rule matched which rows.
- Pytest coverage for the rules, including near-miss cases that must remain unmatched.

## Milestone 4 — Orchestrator

**Status: not started. Blocked on owner.**

- Custom Python state machine and the states listed in [architecture.md](architecture.md).
- Persisted transitions, idempotent retries, and recovery from the last committed state.
- Tests for illegal transitions and interrupted runs.

## Milestone 5 — Discrepancy investigation

**Status: not started. Blocked on owner.**

- Gemini client behind `backend/app/llm_client/`.
- Investigator prompt and structured proposal schema.
- Bounded tools for reading records and checking arithmetic.
- Tests with a fake model client, plus a clearly marked live-call test that does not run unless a key is present.

## Milestone 6 — Independent verification and integrity

**Status: not started. Blocked on owner.**

- Verifier that judges proposals from source rows.
- Deterministic integrity checks that can reject an agent-approved link.
- Human-review state when the verifier disagrees or evidence is insufficient.

## Milestone 7 — Review API and frontend

**Status: not started. Blocked on owner.**

- Initialize the Next.js, TypeScript, and Tailwind CSS application.
- Review queue that shows evidence, verifier outcome, and integrity outcome.
- Record a human decision through the API.

## Milestone 8 — Chaos tests

**Status: not started. Blocked on owner.**

- Fault injection for timeouts, duplicate uploads, partial files, and mid-run interruption.
- Assertions on the resulting orchestrator state and on recovery.

## Milestone 9 — Evaluation harness

**Status: not started. Blocked on owner.**

- Synthetic labelled datasets under `eval/datasets/`.
- A runner that compares system output with those labels.
- Saved baselines under `eval/baselines/` from real runs only.
- Published metrics only after a run, with the dataset and command recorded.

## Milestone 10 — Hackathon submission

**Status: not started. Blocked on owner.**

- Live or otherwise inspectable deployment.
- Setup steps a judge can follow.
- Architecture summary kept consistent with the code.
- Technical walkthrough video.
- Devpost submission that credits third-party components and does not claim results the repo cannot reproduce.

## Working rules for every milestone

- Update `README.md` status when a planned feature becomes real.
- Keep secrets and private financial files out of Git.
- Credit new libraries, models, and templates in the README disclosure section.
- Prefer synthetic data for fixtures, demos, and evaluation.
- Leave the next milestone untouched until the owner requests it.
