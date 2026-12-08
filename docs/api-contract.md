# API contract

**Status: placeholder.** No HTTP API is implemented. FastAPI is not initialized. Nothing in this file is a promise that a route exists. Paths below are reserved names for a later milestone and may change before they are built.

Base URL, authentication, and pagination are undecided.

## Environment

The API process, once it exists, is expected to read:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase API key |
| `GEMINI_API_KEY` | Google Gemini API key |
| `CORS_ORIGINS` | Comma-separated allowed browser origins |

See `backend/.env.example`. Values are not stored in Git.

## Planned resources

These routes are **not implemented**.

### Health

`GET /health`

Placeholder purpose: report that the process is running. No dependency checks are specified yet.

### Reconciliations

`POST /reconciliations`

Placeholder purpose: create a reconciliation run from uploaded or referenced bank, ledger, and invoice inputs.

`GET /reconciliations/{reconciliation_id}`

Placeholder purpose: return run state and a summary of linked, excepted, and waiting items.

`GET /reconciliations/{reconciliation_id}/items`

Placeholder purpose: list canonical records and their current disposition.

### Review

`POST /reconciliations/{reconciliation_id}/items/{item_id}/decision`

Placeholder purpose: store a human reviewer's decision for an item that the pipeline could not accept on its own.

Request and response JSON schemas are not defined yet. They should be added in the milestone that implements the route, together with Pytest coverage.

## Planned error shape

Not implemented. A later contract should use a single error object with at least:

- a stable `code`
- a human-readable `message`
- an optional `detail` object that does not echo secrets or raw financial files

HTTP status codes are not assigned yet.

## Explicit non-goals for this document

- No OpenAPI file is checked in, because there is no application to generate one.
- No example payloads with realistic account numbers, names, or transaction histories.
- No authentication scheme is selected.
