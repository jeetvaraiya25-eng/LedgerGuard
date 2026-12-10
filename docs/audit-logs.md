# Audit logs and execution events

## Audit events

`audit_events` is the application audit log. Rows are inserted by the API and the worker. Ordinary clients have no update or delete route.

Each row has an id, workspace id, optional run id, actor type, actor id, event type, timestamp, resource type, resource id, a correlation id, and sanitized JSON metadata. Actor type is `user`, `worker`, or `system`. The user actor id is the verified token subject. Metadata passes through `sanitize`, which drops keys that look like an API key, password, token, or hidden model reasoning.

Event types written by this phase include `dataset_created`, `file_ingested`, `validation_failed`, `run_created`, `run_cancellation_requested`, `worker_claimed`, `automatic_authorization`, `authorization_rejected`, `review_created`, `review_decided`, `human_authorization`, `run_completed`, `run_failed`, and `chaos_experiment_simulated`. Provider, retry, failover, circuit, and checkpoint events from the resilience layer are copied onto the run when the worker persists the result.

A database trigger rejects `UPDATE` and `DELETE` of `audit_events`. The `authenticated` role also has no write privilege. This is application-level append-only behaviour. It is not cryptographic tamper-proofing. A privileged database administrator can disable the trigger. The API does not claim otherwise.

`GET /workspaces/{workspace_id}/audit` returns the newest events first, with `page` and `page_size`. Another user's workspace returns 404.

## Execution events

`execution_events` is the ordered stream a later dashboard can render. Each row has a monotonic `sequence` for that run, an event type, and a payload. The payload is the same sanitized resilience or progress object. It does not include secrets or hidden reasoning.

`GET /runs/{run_id}/events?after={sequence}` returns events with a sequence greater than `after`.

`GET /runs/{run_id}/events/stream` is Server-Sent Events. The caller must send the bearer token and must own the run's workspace. The cursor is the larger of the `after` query and the `Last-Event-ID` header. Each frame uses that sequence as its SSE id:

```text
id: 12
event: worker_claimed
data: {"event_type":"worker_claimed","payload":{},"sequence":12}
```

The handler polls about twice a second and stops after the run reaches a terminal status, or after two seconds without a new event once the run is already terminal. A disconnected client stops the generator. A reconnect that sends the last id does not repeat that event. CORS allows the `Last-Event-ID` header.

There is no frontend visualization in this phase.
