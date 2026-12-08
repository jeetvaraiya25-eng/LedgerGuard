# Setup

**Status: placeholder.** LedgerGuard is not installable yet. This milestone did not create a Python environment, a Node.js app, or a Supabase project. The commands below are notes for later milestones. Do not treat them as working setup steps.

## What exists today

- Source layout and documentation.
- `backend/.env.example`, with empty values.
- No `pyproject.toml`, `requirements.txt`, `package.json`, lockfile, or database migration.
- No FastAPI app and no Next.js app.

Running a server or a test suite is not possible from this tree.

## Planned prerequisites

Versions are not pinned yet. The planned toolchain is:

- Python 3, for the FastAPI backend and Pytest.
- Node.js, for the Next.js frontend, once that app is initialized.
- A PostgreSQL database via Supabase, once persistence is in scope.
- A Google Gemini API key, once the investigator is in scope.
- Git, already in use.

## Planned environment file

Later, local configuration should be created by copying the example and filling it in outside Git:

```bash
cp backend/.env.example backend/.env
```

`backend/.env` is gitignored. The example file lists these names and nothing else:

| Name | Planned use |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase API key |
| `GEMINI_API_KEY` | Google Gemini API key |
| `CORS_ORIGINS` | Comma-separated allowed browser origins |

Do not put real keys in `backend/.env.example`, in documentation, or in commits.

## Placeholder install notes

**Not executable in this milestone.**

Backend, after a later milestone adds project metadata:

```bash
# Placeholder. There is no Python project to install yet.
# python -m venv .venv
# source .venv/bin/activate
# pip install -e ".[dev]"
```

Frontend, after a later milestone initializes Next.js:

```bash
# Placeholder. frontend/ does not contain a Node.js project yet.
# cd frontend
# npm install
# npm run dev
```

Tests, after Pytest is configured:

```bash
# Placeholder. There are no tests yet.
# pytest
```

## Data handling

Use synthetic records for development, demos, and evaluation. Do not place real bank statements, ledgers, invoices, or exports in the repository. The `.gitignore` file is written to ignore common statement, ledger, and invoice exports, local databases, and secret files. A matching ignore rule is not a substitute for keeping private files out of the worktree.

## When this document should change

Replace a placeholder in the same milestone that makes the corresponding command true. Leave the remaining sections labelled as placeholders until then.
