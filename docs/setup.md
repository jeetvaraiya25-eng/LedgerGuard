# Setup

**Status: local backend, database schema, and frontend.** The FastAPI process and the Next.js site can be started on macOS. Alembic can migrate the configured database. Hosted Supabase, Google, GitHub, and Gemini are used by the deployed site. Local setup still needs the matching environment files. Secrets stay out of Git.

## Prerequisites

- macOS with Python 3.12. The pinned backend dependencies require Python 3.11 or newer. This project uses Python 3.12.
- Git, already in use.
- Node.js 24 LTS for the frontend. Next.js 16 requires Node.js 20.9 or newer and this project rejects Node.js 26 in `engines` because 26 is not the LTS line used here. Homebrew's default `node` may be Current. The keg-only formula is `/opt/homebrew/opt/node@24/bin`. Do not relink it over the default Node.js install.
- A Supabase project, Google OAuth client, GitHub OAuth app, and Gemini key are not required to run the current API or the public site.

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

Run this from `backend/`. `.env` is gitignored. The example file already contains safe defaults for the application name, version, log level, CORS origin, and frontend URL. Fill `DATABASE_URL` locally when you want readiness checks or migrations. Leave `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_KEY`, and `GEMINI_API_KEY` empty until those services are wired up. Never commit the filled file.

`SUPABASE_KEY` is a legacy placeholder. Do not put a Supabase service-role secret in it. OAuth client secrets, when they are created, belong in the Supabase dashboard and the provider consoles, not in Git.

The current API starts if `.env` is absent.

## Start the API

From `backend/` with the virtual environment activated:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Health: http://127.0.0.1:8000/health
- Readiness: http://127.0.0.1:8000/health/ready
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

The health response does not mean a database, authentication provider, or model is available. On the saved local configuration, `GET /health` returned HTTP 200 and `GET /health/ready` returned HTTP 200 with `{"status":"ready","database":"connected"}`. That check does not mean authentication is implemented.

## Database

Use the Supabase session pooler URI, normally port `5432` on `*.pooler.supabase.com`. Put it in `DATABASE_URL`. Percent-encode any reserved characters in the password (`@`, `:`, `/`, `?`, `#`, `[`, `]`). Do not keep the square brackets that the Supabase dashboard draws around the password placeholder. The application preserves the password it receives and does not remove those brackets for you.

If `sslmode` is missing, `disable`, `allow`, or `prefer`, the backend uses `require`. `verify-ca` and `verify-full` stay as written. The client connection to the pooler is TLS. Supabase's pooler may open its own internal connection to Postgres; `pg_stat_ssl` on that backend session can report a different value from the client connection.

The engine uses a pool of two connections, one overflow connection, `pool_pre_ping`, and a 10 second connect timeout. A request session commits when it finishes, rolls back when it fails, and always closes. Process startup does not open the database or create tables.

From `backend/` with the virtual environment activated:

```bash
alembic upgrade head
alembic current
alembic history
alembic downgrade -1
```

`downgrade -1` drops the LedgerGuard profile and workspace tables. It does not drop Supabase Auth tables. Do not run a downgrade against the hosted project unless you intend to remove those two tables.

`GET /health` stays available without `DATABASE_URL`. `GET /health/ready` returns 200 only after `SELECT 1` succeeds.

Do not print `DATABASE_URL` or any key while checking a connection. Report the exception type and SQLSTATE, not the exception text. The application redacts URL passwords, bearer tokens, and Supabase key strings before they reach a log line.

A live check of the saved configuration connected to the LedgerGuard session pooler, ran `SELECT 1`, confirmed client TLS, and found Alembic revision `0001_profiles_workspaces` with the profile and workspace policies still in place. Later revisions through `0005_native_currency` are now applied. A separate `GET` to the Auth health endpoint returned HTTP 200 from GoTrue. That probe is not login, signup, or session handling.

## Frontend

From the repository root, with Node.js 24 LTS on `PATH`:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000. The public page renders without the API. `frontend/.env.example` documents `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Leave the Supabase values empty. Do not put a database URL, service-role key, Gemini key, or OAuth secret in a `NEXT_PUBLIC` variable. `.env.local` is gitignored.

```bash
npm run lint
npm run typecheck
npm test
npm run build
```

`/dev/shell` is a development layout preview. `npm run build` and `npm start` return 404 for that path. Theme choice is stored as `ledgerguard-theme` and is not a login session.

The API client talks to `http://localhost:8000` by default. Start the backend separately when you want the development shell to show liveness and readiness. Open the site as `localhost` so the origin matches `CORS_ORIGINS`.

## Tests

From `backend/` with the virtual environment activated:

```bash
pytest
```

The PostgreSQL tests start a throwaway PostgreSQL 16 server. They find `initdb` on Homebrew, on Debian or Ubuntu (`/usr/lib/postgresql/16/bin`), on `PATH`, or at `LEDGERGUARD_PG_BIN`. On Linux, run them as a non-root user with a UTF-8 locale. They are skipped when PostgreSQL 16 is not installed.

The suite does not need network access, Supabase, or real credentials. Credential tests use fake passwords and fake keys. Live Supabase checks are separate and must not print secrets.

## Data handling

Use synthetic records for development, demos, and evaluation. Do not place real bank statements, ledgers, invoices, or exports in the repository. The `.gitignore` file ignores common statement, ledger, and invoice exports, local databases, virtual environments, and secret files.

## Later milestones

Authentication screens and token checks are in the repository. Live inbox, OAuth consent completion, and several production authentication flows are still manual. The Gemini client is in the repository. A live call stays off until `GEMINI_API_KEY` is set and, for the worker, `LEDGERGUARD_LIVE_GEMINI=1`. Ingestion accepts the eight supported native currencies. Existing workspaces stay USD unless a new workspace is created in another currency. See [authentication.md](authentication.md), [agents.md](agents.md), and [free-deployment.md](free-deployment.md).
