# LedgerGuard

Persistent guidance for anyone working in this repository, including human contributors and coding agents.

## Project overview

LedgerGuard is an autonomous multi-agent financial reconciliation platform for the Zyrelyx Global AI Hackathon 2026. It is intended to reconcile bank statements, accounting ledgers, and invoices using deterministic matching, AI-powered discrepancy investigation, independent verification, human review, financial integrity checks, chaos testing, and reproducible evaluation.

The product goal is a reviewable reconciliation workflow: source documents go in, proposed matches and exceptions come out, and a person accepts anything that deterministic rules and integrity checks cannot settle on their own. The system is a solo project owned by Jeet Varaiya.

This repository currently holds the project foundation only. Application code, agents, the frontend, database connectivity, and evaluation runs are later milestones. Do not describe planned work as implemented. Do not invent performance metrics, test results, or completed functionality.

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
- `backend/.env.example` may list variable names only. Real values belong in an untracked local `.env`.
- Do not commit customer bank statements, ledgers, invoices, exports, or other private datasets.
- Synthetic evaluation data, when it is added later, must be clearly synthetic and free of real account numbers, names, and transaction histories.

## Hackathon disclosure

Follow the official Zyrelyx Global AI Hackathon rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules

- Build core application code, agent and orchestration logic, prompts, and creative assets during the submission window, which ends December 31, 2026.
- Open-source libraries, frameworks, public APIs, pre-trained foundation models, and starter templates are allowed only when they are credited in this repository and in the Devpost submission.
- Record third-party components in `README.md` as they are introduced.
- Do not fabricate benchmarks, metrics, or demo results.
- Keep a clear line between planned design and working software.
- AI coding assistance may be used. Disclose it in the repository. Do not list an AI tool as a Git author or co-author.

## Planned technology stack

These choices are the project standard. They are not installed or initialized yet.

- Backend: Python, FastAPI
- Frontend: Next.js, TypeScript, Tailwind CSS
- Database: PostgreSQL through Supabase
- Primary AI provider: Google Gemini
- Orchestration: a custom Python state machine
- Testing: Pytest
- Version control: Git and GitHub

Do not add a second orchestration framework, a second primary model provider, or an alternate application stack unless the owner explicitly asks.

## How to work in this repository

- Read `README.md`, `docs/architecture.md`, and `docs/roadmap.md` before implementing a milestone.
- Treat `docs/api-contract.md` and `docs/setup.md` as labelled placeholders until an implementation milestone replaces each placeholder with a real contract or a real setup step.
- Keep documentation aligned with the code. When a feature lands, update the status language in the same change.
- Prefer small, reviewable changes that match the current milestone.
- Do not start the next development milestone until Jeet Varaiya explicitly instructs you to do so.
- Do not install dependencies, connect to Supabase, or call Gemini unless the active milestone says to.

## Current milestone

The active milestone is the project foundation: repository layout, documentation, ignore rules, and environment variable names. Further product work waits for an explicit instruction from the owner.
