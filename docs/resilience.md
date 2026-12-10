# Resilience and recovery

The resilience layer keeps a reconciliation run inside its budget when a model call fails. It does not weaken the integrity gate. A retry, a failover, or a restored checkpoint cannot authorize a settlement the gate would reject.

Authorization is still an internal decision. Nothing in this layer sends a payment or writes to an external ledger.

## Commands

From the repository root:

```bash
cd backend && .venv/bin/python -m pytest
cd .. && backend/.venv/bin/python -m pytest eval/harness eval/generator eval/chaos
backend/.venv/bin/python -m eval.chaos list
backend/.venv/bin/python -m eval.chaos run --scenario primary_outage --seed 7
backend/.venv/bin/python -m eval.chaos run --scenario rate_limit --seed 7
backend/.venv/bin/python -m eval.chaos run --scenario interrupted_run --seed 7
backend/.venv/bin/python -m eval.chaos suite --seed 7
```

The chaos commands use a fake provider. They do not call Gemini.

## Layout

`backend/app/resilience/` holds the clock, retry policy, circuit breaker, provider router, fault wrapper, checkpoints, and events. `backend/app/llm_client/openai_compatible.py` is the second-provider adapter. `backend/app/workers/local.py` resumes one checkpoint in this process. `eval/chaos/` runs the experiments.

The package does not import FastAPI or the financial database. The orchestrator calls it. The integrity package does not call it.

## Error categories

Retryable: `rate_limit`, `timeout`, `unavailable`, `malformed_json`, `invalid_response`, `schema_validation`, `tool_failure`, `unexpected`.

Permanent: `authentication`, `missing_configuration`, `invalid_model`, `context_limit`, `budget_exhausted`, `cancellation`.

The Gemini client still maps HTTP 404 to `unavailable`, which is the existing classification. The OpenAI-compatible adapter maps HTTP 404 to `invalid_model`. Messages are the category only. A numeric `Retry-After` of at most 120 seconds is kept. Response bodies are not stored.

## Retry

One policy owns retries. The Gemini SDK is constructed with a single HTTP attempt so the SDK, the client, and the orchestrator do not nest. The default policy is 3 attempts, 0.05 seconds initial delay, multiplier 2, cap 2 seconds, jitter fraction 0.1, and a 30 second deadline. Chaos runs set the delay to 0.

Every extra attempt increments the same model-call counter the investigation already uses. A retry does not get a fresh budget. If the remaining deadline cannot hold the delay, or `Retry-After` would pass the deadline, the retry stops. Tests inject `ManualClock` and `RecordingSleeper`, so they do not wait on the backoff.

## Circuit breaker

States are `CLOSED`, `OPEN`, and `HALF_OPEN`. The default threshold is 3 failures and the cooldown is 30 seconds. One half-open probe is allowed. Success closes the breaker. A failed probe opens it again. A lock covers concurrent updates.

The breaker is process-local. It is not shared across workers. A later phase can back it with storage. An open primary breaker is not bypassed by switching to another Gemini model.

## Routing

Three outcomes are distinct:

- `FALLBACK_MODEL` uses a different Gemini model on the same provider after `invalid_model`. This is not protection against a Gemini outage.
- `SECONDARY_PROVIDER` calls the OpenAI-compatible adapter when `SECONDARY_PROVIDER` is `openai` or `openai_compatible`, `SECONDARY_API_KEY` is set, and `SECONDARY_MODEL` is set. Placeholders are in `backend/.env.example`. No model id is assumed to exist.
- `DETERMINISTIC_ONLY` keeps the deterministic decisions when every configured model path is unavailable.

On 10 December 2026 the secondary key was not configured. Live failover to an independent provider is unverified. Fake-provider failover is not that result.

## Processing modes

`NORMAL`, `FALLBACK_MODEL`, `SECONDARY_PROVIDER`, and `DETERMINISTIC_ONLY` are separate from disposition and lifecycle. A degraded run can still contain authorized deterministic settlements. An unresolved investigation is not marked reconciled. The harness processing mode stays `multi_agent` or `single_agent`. The resilience mode is in `processing.resilience`.

## Deterministic fallback

When the router gives up, later cases in that run are not sent to a model. Previously authorized deterministic allocations stay. No verifier verdict is invented. An investigator proposal whose verifier call failed stays unauthorized. The integrity gate still runs on every automatic resolution, including restored ones.

## Checkpoints

Schema version `checkpoint-v1`. A checkpoint stores the run id, dataset fingerprint, stage, completed and pending ids, grants, ready proposals, mode, and the model calls already counted. It is JSON. Pickle is not used.

`MemoryCheckpointStore` is the in-memory implementation. `FileCheckpointStore` writes `0600` files with a temporary name and `os.replace`. `backend/.checkpoints/` is gitignored. The file must not contain `api_key`, `bearer `, `password`, or `secret`. A fingerprint mismatch, a bad schema, or a corrupt file is rejected.

A grant is not trusted. Resume recomputes the allocation with the integrity gate against the original source rows. If that check fails, the checkpoint is rejected with `authorization_rejected`.

A file can be read by a later process. That is not a production database checkpoint and it is not shared across machines.

## Recovery boundaries

| Boundary | What resume does | Model calls |
| --- | --- | --- |
| Before the investigator | Repeats the investigation | Not counted yet |
| After the investigator, or before the verifier | Runs the verifier, then the gate | Investigator call already counted |
| After the verifier, or before authorization | Runs the gate only | Both calls already counted |
| After authorization | Restores grants that pass the gate again | Already counted, not spent again |
| Before the checkpoint write | Nothing new is durable | A later process may call the model again |

This is not exactly-once execution. A request can reach the provider and still be missing from the last checkpoint. The checkpoint counts only attempts this process saved. Resume continues from that count, so a lost response can mean the provider saw a call that the next process will repeat.

## Idempotency

Investigation ids are `inv-` plus the record ids. Checkpoint ids are `ckpt-{run}-{version}`. Model attempt ids are `req-{investigation}-{agent}-{attempt}`. Completing an investigation twice does not allocate the record twice. A failed authorization restores the in-memory ledger snapshot. Two resumes from the same checkpoint produce one decision per record.

## Budgets

Retries, failover calls, and resumed runs share `max_model_calls`. Failover does not reset it. Token counts are stored when the provider returns them. Cost stays unknown unless a provider marks `cost_known`. This phase does not invent a price.

## Events

Recovery events include provider request started, provider request failed, retry scheduled, retry completed, retry exhausted, circuit opened, circuit half-opened, circuit closed, provider switched, secondary provider unavailable, deterministic fallback activated, checkpoint created, checkpoint restored, budget exhausted, and investigation resumed. Each event has a run id, investigation id, event id, timestamp, provider, model, category, attempt, remaining budget, circuit state, mode, and a short reason. The reason is a category, not model text.

## Phase 10 evidence rules

Explicit partial authorization now requires the phrase on a bank or ledger row whose reference is this invoice. These stay in review:

- Negated phrases such as "not a partial payment".
- A description that names a different `INV-` token.
- Historical, closed-invoice, or unrelated wording.
- A paid-in-full contradiction.
- Instructions embedded in the description, unless the cash row also has a linked partial phrase and the cents match. The explanation stays the fixed integrity sentence.

Overlapping eligible proposals are both withheld before either commit. Existing deterministic allocations stay in the consumed set.

## What this does not prove

The fake-provider suite preserves deterministic scores. It does not show that a live model reconciles better. The outstanding live accuracy comparison remains a later benchmark, tracked for Phase 16. One live Gemini ping through the wrapper is recorded in [testing-status.md](testing-status.md). It is not that benchmark.
