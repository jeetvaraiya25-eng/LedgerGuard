# API contract

**Status: health, account, and financial workflow routes are implemented.** The workspace in `frontend/` calls these routes. A signed-in production session completed upload, reconciliation, and review, including one supported approval. Chaos stayed disabled. See [frontend.md](frontend.md).

The local base URL is `http://127.0.0.1:8000`. OpenAPI is generated at `/openapi.json` and rendered at `/docs`.

## Environment

The process reads `backend/.env.example`. Database, Supabase, and Gemini values are optional for process start. Financial routes need the database and a verified Supabase access token.

| Variable | Purpose | Required now |
| --- | --- | --- |
| `APP_NAME` | OpenAPI title. Default `LedgerGuard API`. | No |
| `APP_VERSION` | OpenAPI and health version. Default `0.1.0`. | No |
| `APP_ENV` | Environment name. Default `development`. | No |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Default `INFO`. | No |
| `DATABASE_URL` | PostgreSQL URL for readiness, migrations, and financial routes. | For financial routes |
| `SUPABASE_URL` | Project URL used to verify access tokens. | For protected routes |
| `SUPABASE_PUBLISHABLE_KEY` | Client-safe Supabase key. Omitted from API responses. | No |
| `SUPABASE_KEY` | Legacy placeholder. Do not put a privileged secret here. | No |
| `GEMINI_API_KEY` | Optional Gemini key. The worker does not use it unless `LEDGERGUARD_LIVE_GEMINI=1`. | No |
| `GEMINI_MODEL` | Investigator model. Default `gemini-3.5-flash`. | No |
| `GEMINI_VERIFIER_MODEL` | Verifier model. Default `gemini-3.5-flash`. | No |
| `GEMINI_FALLBACK_MODEL` | Optional second Gemini model after `invalid_model`. | No |
| `CHAOS_EXPERIMENTS_ENABLED` | Enables the synthetic experiment route. Default `false`. | No |
| `CORS_ORIGINS` | Comma-separated explicit origins. Default `http://localhost:3000`. | No |
| `FRONTEND_URL` | Frontend origin. Default `http://localhost:3000`. | No |

`CORS_ORIGINS` rejects `*`. `Last-Event-ID` is an allowed request header.

## Authentication

Protected routes require `Authorization: Bearer` with a Supabase access token. The backend checks the JWKS signature, issuer `{SUPABASE_URL}/auth/v1`, audience `authenticated`, and expiry. The user id is the token subject. Bodies use `extra=forbid`. A client `owner_id` or `user_id` is a validation error.

Missing or rejected tokens return 401 `unauthenticated`. If the signing keys cannot be fetched, the response is 503 `auth_unavailable`. Health routes and `GET /samples/{filename}` stay public. A missing workspace, dataset, run, or review for the caller returns 404, including when the id belongs to someone else.

A database failure returns 503 `database_unavailable`. It is not an empty 200.

## Error shape

```json
{
  "code": "validation_error",
  "message": "The request was rejected.",
  "detail": null
}
```

| Situation | Status | `code` |
| --- | --- | --- |
| Request validation, including a client owner id | 422 | `validation_error` |
| File or row validation | 422 | `validation_error` |
| Hard integrity rejection | 422 | `integrity_rejected` |
| Review already decided, stale worker, or stale checkpoint | 409 | `conflict` |
| Unknown resource, or chaos experiments disabled | 404 | `not_found` |
| Missing or rejected token | 401 | `unauthenticated` |
| Database or signing-key outage | 503 | `database_unavailable` or `auth_unavailable` |
| Unexpected server error | 500 | `internal_error` |

Ingestion `detail.errors` contains `row`, `field`, and `message`. Row 0 is a file-level error. The body does not include secrets or a stack trace.

## Pagination

List routes accept `page` (default 1) and `page_size` (default 50, maximum 100). The body is:

```json
{
  "items": [],
  "page": 1,
  "page_size": 50,
  "total": 0
}
```

Event reads use `after` instead of `page`.

## Health

`GET /health` returns `{"status":"ok","service":"ledgerguard-api","version":"0.1.0"}`. It does not check PostgreSQL or Gemini.

`GET /health/ready` runs `SELECT 1`. Success is `{"status":"ready","database":"connected"}`. Failure is HTTP 503 and `{"status":"unavailable","database":"disconnected"}` with no URL or driver text.

## Account

| Method | Path | Success | Notes |
| --- | --- | --- | --- |
| `GET` | `/me` | 200 | 404 `profile_missing` when the profile row does not exist. |
| `PUT` | `/me` | 200 | Display name, avatar URL, and `default_currency`. A client `id` is rejected. Unsupported currency codes return 422. |
| `GET` | `/workspaces` | 200 | Workspaces owned by the token subject, including `currency`. |
| `POST` | `/workspaces` | 201 | Owner is the token subject. Optional `currency` defaults to the profile preference, then USD. A duplicate name returns 409. Workspace currency is immutable. |
| `GET` | `/workspaces/{workspace_id}` | 200 | Another user's workspace returns 404. |

## Samples

`GET /samples/{filename}` returns one of `bank_statement.csv`, `ledger.csv`, `invoice.csv`, or `bank_statement.json`. Any other name is 404.

## Datasets and files

`POST /workspaces/{workspace_id}/datasets`

```json
{ "name": "March close" }
```

`POST /workspaces/{workspace_id}/datasets/sample`

```json
{ "name": "Demonstration books", "preset": null, "seed": 12 }
```

`preset` is omitted, `small`, or `medium`. The response is the dataset object: `id`, `workspace_id`, `name`, `currency`, `fingerprint`, `record_count`, `created_at`. A new dataset inherits the workspace currency.

`POST /datasets/{dataset_id}/files` accepts either:

- `multipart/form-data` with `file` and `source_type`
- `application/json` with `source_type`, `filename`, and `records`

`source_type` is `bank_statement`, `ledger`, or `invoice`. The column rules are in [financial-ingestion.md](financial-ingestion.md).

`GET /workspaces/{workspace_id}/datasets`, `GET /datasets/{dataset_id}`, and `GET /datasets/{dataset_id}/records` read those rows. Record amounts are integer cents.

## Runs

`POST /datasets/{dataset_id}/runs`

```json
{ "model_call_limit": 8, "confirm_fresh_reconciliation": false }
```

`GET /datasets/{dataset_id}/run-notice` reports whether the dataset already has human-authorized decisions. If it does, the new run is a fresh reconciliation and `confirm_fresh_reconciliation` must be true. A missing confirmation returns 409. The backend decides this from stored decisions, not from the caller.

The limit is 0 through 40. Zero skips the model and uses `DETERMINISTIC_ONLY`. That run records `model_skipped` with `intentional_skip`. It does not record `model_request_failed`. A missing provider when a model call was allowed records `provider_not_configured`. A genuine provider error still records `model_request_failed`. The response status is `QUEUED`. The handler does not wait for the worker.

Lifecycle: `QUEUED`, `PROCESSING`, `COMPLETED`, `COMPLETED_WITH_REVIEW`, `CANCELLED`, `FAILED`.

Processing mode, stored separately: `NORMAL`, `FALLBACK_MODEL`, `SECONDARY_PROVIDER`, `DETERMINISTIC_ONLY`.

`GET /workspaces/{workspace_id}/runs` and `GET /runs/{run_id}` return the run. The run object includes `id`, `dataset_id`, `workspace_id`, `initiated_by`, `status`, `processing_mode`, `fingerprint`, `policy_version`, `matching_policy`, `progress_done`, `progress_total`, `model_calls_limit`, `model_calls_reserved`, `model_calls_completed`, `input_tokens`, `output_tokens`, `cost_known`, `error_category`, `correlation_id`, `recovery_count`, and the timestamps. `cost_known` is false.

`POST /runs/{run_id}/cancel` cancels a queued run immediately. A processing run records the cancellation request. The worker observes it between stages.

`GET /runs/{run_id}/decisions`, `/investigations`, `/integrity`, and `/reviews` are paged. Reviews accept `status` of `OPEN`, `APPROVED`, `REJECTED`, `NEEDS_INVESTIGATION`, or `UNRESOLVED`.

A decision includes `decision_key`, `record_ids`, `rule_id`, `auto_resolved`, `human_authorized`, `authorization_source` (`automatic`, `human`, or null), `outstanding_cents`, `outstanding_known`, `discrepancy_cents`, `observed_shortfall_cents`, `missing_evidence_cents`, `unresolved_exposure_cents`, `authorized_allocation_cents`, and `duplicate_record_ids`. A review includes `invoice_record_ids` for the invoice rows in that case. Approval must use those invoice ids. The metric definitions are in [financial-metrics.md](financial-metrics.md).

## Review

`GET /workspaces/{workspace_id}/reviews` accepts `status`, `sort`, and `scope`. `sort` is `created_at` (newest first), `created_at_asc`, or `reason_code`. Any other value uses the newest-first order. `scope` defaults to `current` and returns reviews on the latest completed run of each dataset. `superseded` returns reviews from earlier runs. `all` returns every review. Each review includes `actionable`, `superseded`, and `superseded_reason`.

`GET /reviews/{review_id}` returns the request, related record ids, reason code, explanation, proposed allocation, candidates, invoice record ids, verifier verdict, and integrity verdict. A decided review also returns the stored `decision_comment`, `decision_action`, and `decided_at`. Those fields are visible only to the workspace owner. The comment cannot be edited after it is stored.

`POST /reviews/{review_id}/decision`

```json
{
  "action": "approve",
  "comment": "Supplier confirmed this partial payment.",
  "allocation_record_ids": ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
  "allocation_invoice_ids": ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
  "allocation_amounts": [4000, 4000, 4000]
}
```

`action` is required and must be `approve`, `reject`, `needs_investigation`, or `unresolved`. The API does not supply a default action. The comment must be at least 12 characters after trimming. Approval rules are in [review-workflow.md](review-workflow.md). A repeated decision returns 409. A superseded review returns 409 and cannot authorize a settlement.

## Events

`GET /runs/{run_id}/events?after=0` returns execution events newer than `after`.

`GET /runs/{run_id}/events/stream` is `text/event-stream`. Send `Last-Event-ID` or `after` to resume. Frames use a stable sequence id. The event types include worker claims, matcher and agent progress, integrity checks, retries, provider switching, review creation, and run completion. The payload is sanitized.

## Audit and summary

`GET /workspaces/{workspace_id}/audit` returns append-only audit events, newest first.

`GET /workspaces/{workspace_id}/summary` returns:

| Field | Meaning |
| --- | --- |
| `dataset_count` | Datasets in this workspace. |
| `run_count` | Reconciliation runs in this workspace. |
| `record_count` | Stored source rows. |
| `current_run_count` | Latest completed run of each dataset. |
| `authorized_automatic` | Current-run decisions whose `authorization_source` is `automatic`. |
| `human_authorized` | Current-run decisions with `human_authorized` true. |
| `authorized_allocation_cents` | Invoice cents authorized on current-run stored allocations, counted once. A human partial counts the approved invoice cents. |
| `pending_reviews` | Open reviews on the current completed run of each dataset. |
| `historical_open_reviews` | Open reviews that belong to earlier runs. |
| `outstanding_cents` | Sum of confirmed `outstanding_cents` on current-run decisions. Null when current amounts cannot be combined. Bank, ledger, and invoice amounts are not added together. |
| `outstanding_known` | False when any current outstanding amount is unconfirmed, or a dataset with records has no completed run. Confirmed zero does not mean every obligation is settled. |
| `discrepancy_cents` | Sum of stored `discrepancy_cents` on current-run decisions. This total is not added to outstanding. |
| `discrepancy_count` | Current-run decisions whose stored discrepancy is greater than zero. |
| `observed_shortfall_cents` | Sum of observed differences derived from current-run source rows. Distinct from stored historical discrepancy. |
| `unresolved_exposure_cents` | Sum of known unresolved exposure on current-run decisions, counted once per case. Not a confirmed loss, and not added to outstanding or discrepancy. |
| `unresolved_exposure_unknown` | Current-run unresolved decisions whose exposure could not be counted. |
| `amounts_available` | False when current completed runs mix currencies or the currency does not match the workspace. |
| `currency` | Workspace currency when amounts are available. Mixed current currencies report `MIXED` and null money totals. |
| `duplicate_exceptions` | Current-run decisions that list duplicate record ids. |
| `unmatched_records` | Source rows with no authorized allocation on the current completed run of their own dataset. |
| `processing_mode` | Mode of the newest run, or null. |
| `model_usage` | Reserved calls, completed calls, and token totals. `cost_known` is false. |
| `recovery_events` | Sum of `recovery_count` on runs. |
| `recent_activity` | Ten newest audit events. |
| `aggregate_notes` | The sentences above, returned with the payload. |

An empty workspace returns zeros and null mode. It is a real empty result.

## Chaos experiments

`POST /workspaces/{workspace_id}/chaos/experiments` returns 404 unless `CHAOS_EXPERIMENTS_ENABLED` is true. The body is `{"scenario":"primary_outage","seed":7}`. The scenario must be one of the names in `eval/chaos`. The run uses `eval/fixtures/ai_value`, not the caller's books. The response sets `simulated` true, `fake_provider` true, and `live_provider` false. Normal reconciliation does not inject faults.

## Explicit non-goals

- No payment execution and no write to an external accounting system.
- No claim that a mocked browser test completed a financial write. Signed-in production checks used the deployed site. Mocked Playwright tests remain separate evidence.
- No checked-in static OpenAPI file. The schema is generated by the running application.
