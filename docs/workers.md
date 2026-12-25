# Workers and recovery

The API inserts a `reconciliation_jobs` row and returns. A standalone process, or the optional combined worker inside the API process, claims that job. The request does not wait for matching or a model call. Free hosting uses the combined worker. See [free deployment](free-deployment.md).

## Start the worker

From `backend/`:

```bash
.venv/bin/python -m app.workers --once
.venv/bin/python -m app.workers
```

`--worker-id` sets the claim identity. `--poll-seconds` defaults to 1. `--once` claims at most one job.

Set `LEDGERGUARD_COMBINED_WORKER=1` to start one worker thread with the API. Leave it unset for local API work and for the standalone command. The combined thread processes one job at a time, backs off while the queue is empty, and wakes after a committed run insert.

Live Gemini stays off unless `LEDGERGUARD_LIVE_GEMINI=1` is set in the process environment and a key is configured. With APP_ENV=production the worker refuses startup unless live execution is enabled. An explicit live request always requires a key. The default local development worker uses the local controlled provider, which returns `INSUFFICIENT_EVIDENCE` and leaves uncertain rows for review. Do not set the live flag for ordinary persistence tests.

## Claim

`claim_next` recovers expired leases, then updates one queued or expired job:

```sql
UPDATE ... WHERE id = (
  SELECT id FROM reconciliation_jobs
  WHERE ...
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
```

The update increments `fence` and `attempts`, sets the worker id, sets `RUNNING`, and sets `lease_until`. The run moves to `PROCESSING`. The claim transaction commits before any model call. Two workers cannot hold the same active job. A second claim of a running, unexpired job returns nothing.

The default lease is 120 seconds. The worker loop heartbeats the active claim. `MAX_ATTEMPTS` is 3. After that, an expired job is failed instead of claimed again.

## Fence

A result commit includes the worker id, the fence, status `RUNNING`, and `lease_until` still in the future. A worker that lost the lease gets `stale_worker` and its transaction rolls back. The fence is the fencing token.

## Checkpoints

`PostgresCheckpointStore` writes `checkpoint-v1` payloads to `run_checkpoints`. The memory and file stores remain for in-process and development use. A save rejects a version that is not newer than the latest stored version. A load checks the dataset fingerprint and the schema, then `revalidate_grants` runs the integrity gate against the original source rows. A checkpoint's own authorization flag is not trusted.

Decision persistence and the checkpoint write are separate committed transactions. Persistence runs the integrity gate again before it inserts allocations. On resume, the next checkpoint version starts at the loaded version plus one.

A simulated interruption uses `interrupt_stage`. A process-kill test starts a child that reserves a model attempt and then sleeps. The parent terminates that child. The reserved row remains. That kill is a real process exit. It is not the same as the simulated stage interrupt.

## Model-attempt budget

Before `provider.complete`, `ReservingProvider` inserts a `model_attempts` row with status `RESERVED` and increments `model_calls_reserved` while the run row is locked. That transaction commits before the provider is called. After a response, the same row becomes `COMPLETED` or `FAILED`. A crash after the reservation leaves `RESERVED`, and that row still counts against the budget. Retries, failover, and restart do not reset the counter. A second worker cannot pass a budget the first worker already reserved. This is not exactly-once delivery to the provider: the provider may have received a call whose response was never stored.

## Provider classification

A Gemini HTTP 404, or a body status of `NOT_FOUND` or `MODEL_NOT_FOUND`, is `invalid_model`. `invalid_model` is permanent, so the router does not retry that model. If `GEMINI_FALLBACK_MODEL` is set and the circuit is closed, the next call uses that model and the mode becomes `FALLBACK_MODEL`. A 404 whose status is `UNAVAILABLE` stays `unavailable`. `DEADLINE_EXCEEDED` and HTTP 504 stay `timeout`.

## Measured local times

These numbers are from one temporary local PostgreSQL 16 cluster on 10 December 2026. `model_call_limit` was 0, so the provider was not called. The times include API, database, and matcher work. They are not model latency and they are not hosted-Supabase measurements.

| Step | 99 records | 999 records |
| --- | ---: | ---: |
| Dataset create plus three file uploads | 38.052 ms | 122.114 ms |
| Run creation | 3.731 ms | 2.487 ms |
| Job claim | 2.707 ms | 1.271 ms |
| Reconcile, persist, and audit | 54.322 ms | 489.309 ms |
| Dashboard summary | 6.525 ms | 8.398 ms |

The record counts are 99 and 999 because the fixture builds exact trios. Resume of the six-row demonstration after a simulated interrupt took 14.325 ms, including revalidation and persistence. Audit writes are inside the reconcile time. They were not timed as a separate query.

## Release controls

See the [security hardening guide](security-hardening.md) for admission limits, per-attempt reservations, termination and recovery, and the required usage-limit schema.
