# Setup

**Status: backend only.** The FastAPI process can be installed and started on macOS. The Next.js app is not initialized. Supabase, Google, GitHub, and Gemini are not connected.

## Prerequisites

- macOS with Python 3.12. The pinned backend dependencies require Python 3.11 or newer. This project uses Python 3.12.
- Git, already in use.
- Node.js is not required yet. The frontend has not been created.
- A Supabase project, Google OAuth client, GitHub OAuth app, and Gemini key are not required to run the current API.

Confirm the interpreter:

```bash
python3.12 --version
```

Homebrew installs it as `/opt/homebrew/bin/python3.12` when `python3.12` is not already on `PATH`.

## Backend virtual environment

From the repository root:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The virtual environment is `backend/.venv`. It is gitignored. Do not install these packages into the Conda base environment or into the system Python.

Leave the shell in `backend/` for the commands below. That is the documented working directory. Configuration reads `backend/.env` from the package location, so starting Uvicorn from `backend/` picks up that file when it exists.

## Environment file

```bash
cp .env.example .env
```

Run this from `backend/`. `.env` is gitignored. The example file already contains safe defaults for the application name, version, log level, CORS origin, and frontend URL. Leave `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_KEY`, and `GEMINI_API_KEY` empty until a later milestone needs them.

`SUPABASE_KEY` is a legacy placeholder. Do not put a Supabase service-role secret in it. OAuth client secrets, when they are created, belong in the Supabase dashboard and the provider consoles, not in Git.

The current API starts if `.env` is absent.

## Start the API

From `backend/` with the virtual environment activated:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Health: http://127.0.0.1:8000/health
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

The health response does not mean a database, authentication provider, or model is available.

## Tests

From `backend/` with the virtual environment activated:

```bash
pytest
```

The suite does not need network access, Supabase, or real credentials.

## Frontend

**Not executable.** `frontend/` does not contain a Node.js project yet.

```bash
# Placeholder. Do not run this yet.
# cd frontend
# npm install
# npm run dev
```

## Data handling

Use synthetic records for development, demos, and evaluation. Do not place real bank statements, ledgers, invoices, or exports in the repository. The `.gitignore` file ignores common statement, ledger, and invoice exports, local databases, virtual environments, and secret files.

## Later milestones

Authentication setup, database migrations, and Gemini calls are described as plans in [authentication.md](authentication.md) and [roadmap.md](roadmap.md). They are not part of the commands above.
