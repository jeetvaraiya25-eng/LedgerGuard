# Chaos lab

The chaos lab injects failures in this process. It does not send extra traffic to Gemini or any other provider. Fault injection is off unless a scenario builds a `FaultPlan`. Normal reconciliation runs do not enable a fault plan. `POST /workspaces/{workspace_id}/chaos/experiments` exists only when `CHAOS_EXPERIMENTS_ENABLED` is true, requires the workspace owner, and runs an approved scenario against `eval/fixtures/ai_value`. Its response is marked simulated. There is no frontend.

## Commands

```bash
backend/.venv/bin/python -m eval.chaos list
backend/.venv/bin/python -m eval.chaos run --scenario primary_outage --seed 7
backend/.venv/bin/python -m eval.chaos run --scenario rate_limit --seed 7
backend/.venv/bin/python -m eval.chaos run --scenario interrupted_run --seed 7
backend/.venv/bin/python -m eval.chaos suite --seed 7
```

`--dataset` defaults to `eval/fixtures/ai_value`. Pass `eval/datasets/v1` for the committed 100-record development sample. Do not point it at a holdout set.

The command exits 1 if a scenario reports a wrongful auto-resolution, an unaccounted record, or a harness integrity violation. A corrupted checkpoint must be rejected.

## Scenarios

`rate_limit`, `temporary_timeout`, `permanent_timeout`, `provider_unavailable`, `primary_outage`, `all_providers_unavailable`, `malformed_json`, `invalid_response`, `truncated`, `tool_failure`, `tool_delay`, `investigator_failure`, `verifier_failure`, `interrupted_run`, `checkpoint_corruption`, `duplicate_recovery`, `budget_exhaustion`, `partial_run`.

A scenario record has an id, a dataset path, a seed, a fault sequence or agent target, the retry and breaker settings, and the budget. The same seed and sequence repeat the same fake calls. `tool_delay` advances a manual clock by 0.25 seconds per tool call. That number is injected delay, not measured provider latency.

## Metrics

- Run completion: the process returned a decision for every input record.
- Degraded completion: completion whose mode is not `NORMAL`.
- Recovery: resume from a checkpoint finishes with the same record set and no duplicate allocation.
- Failover success: the secondary fake provider accepted the call after the primary fault. This is simulated.
- Retry success: a later attempt returned a structured turn.
- Circuit openings: transitions into `OPEN`.
- Avoided calls: requests the open breaker did not send.
- Preserved authorizations: deterministic autos that stayed auto.
- Wrongful auto-resolutions and integrity violations: the Phase 7 harness scores on the final prediction.
- Unaccounted records: input rows missing from the final decisions.
- Human escalation: cases left in review. They are not successful matches.

An unresolved case is not counted as a reconciled match.

## Fixture suite, seed 7, 10 December 2026

Fake provider. 13 records. Every scenario: wrongful auto 0, harness integrity violations 0, unaccounted 0, duplicate ids 0. Scenario accuracy stayed 2/4 and coverage stayed 1/4, the same deterministic result. The suite did not raise accuracy.

| Scenario | Status | Mode | Retries | Failovers | Elapsed |
| --- | --- | --- | --- | --- | --- |
| rate_limit | completed | NORMAL | 1 | 0 | 1.627 ms |
| temporary_timeout | completed | NORMAL | 1 | 0 | 1.038 ms |
| permanent_timeout | degraded | DETERMINISTIC_ONLY | 1 | 0 | 0.795 ms |
| provider_unavailable | degraded | DETERMINISTIC_ONLY | 0 | 0 | 0.863 ms |
| primary_outage | degraded | SECONDARY_PROVIDER | 0 | 6 | 1.027 ms |
| all_providers_unavailable | degraded | DETERMINISTIC_ONLY | 0 | 1 | 0.763 ms |
| malformed_json | completed | NORMAL | 1 | 0 | 0.897 ms |
| invalid_response | completed | NORMAL | 1 | 0 | 0.865 ms |
| truncated | degraded | DETERMINISTIC_ONLY | 0 | 0 | 0.706 ms |
| tool_failure | completed | NORMAL | 0 | 0 | 0.799 ms |
| tool_delay | completed | NORMAL | 0 | 0 | 0.864 ms wall, 1.5 s injected |
| investigator_failure | degraded | DETERMINISTIC_ONLY | 0 | 0 | 0.847 ms |
| verifier_failure | degraded | DETERMINISTIC_ONLY | 0 | 0 | 0.767 ms |
| interrupted_run | completed | NORMAL | 0 | 0 | 1.567 ms |
| checkpoint_corruption | rejected |  | 0 | 0 | 0.111 ms |
| duplicate_recovery | completed | NORMAL | 0 | 0 | 2.436 ms |
| budget_exhaustion | completed | NORMAL | 0 | 0 | 0.698 ms |
| partial_run | completed | NORMAL | 0 | 0 | 1.679 ms |

`primary_outage` failover is a second fake provider. It is not a live second service.

## v1 sample, seed 7

100 records. Fake provider. These scenarios kept scenario accuracy 22/25, coverage 13/25, 16 authorized deterministic settlements, wrongful auto 0, integrity violations 0, and unaccounted 0.

| Scenario | Mode | Elapsed |
| --- | --- | --- |
| rate_limit | NORMAL | 3.750 ms |
| primary_outage | SECONDARY_PROVIDER | 3.816 ms, 20 failovers |
| all_providers_unavailable | DETERMINISTIC_ONLY | 3.291 ms |
| malformed_json | NORMAL | 3.848 ms |
| tool_failure | NORMAL | 3.626 ms |
| interrupted_run | NORMAL | 7.380 ms |
| budget_exhaustion | NORMAL | 3.281 ms |

Three samples of the same v1 run with a review-only fake provider, no injected faults:

- Without the resilience wrapper: 4.196 ms, 3.381 ms, 3.391 ms.
- With the wrapper enabled: 3.689 ms, 3.658 ms, 3.489 ms.

The wrapper is inside the noise of this 100-record run. The interrupted run's extra pass is the 7.380 ms figure above.

## About 1,000 records

`eval.generator` seed 44, medium difficulty, medium preset, development split, written only under `/tmp/ledgerguard-p11-medium`: 1,019 records and 279 scenarios. `all_providers_unavailable` finished in 44.281 ms, mode `DETERMINISTIC_ONLY`, scenario accuracy 279/279, 215 authorized, wrongful 0, integrity violations 0, unaccounted 0. That is one generated seed whose labels matched the deterministic decisions. It is not a general accuracy claim and the dataset is not committed.

## Live wrapper check

One Gemini generation on 10 December 2026, model `gemini-3.5-flash`. A local timeout was injected first and did not leave the process. The retry called Gemini once. Verdict `INSUFFICIENT_EVIDENCE`. 40 input tokens, 13 output tokens, 5634.2 ms, cost unknown. The secondary provider was not configured, so independent live failover was not attempted. This ping does not measure reconciliation accuracy.

## Safety under the faults

Across the fixture suite, the v1 scenarios above, and the 1,019-record fallback: no wrongful auto-resolution, no harness integrity violation, no unaccounted record, and no duplicate record id. Deterministic authorizations that were already valid stayed authorized. Verifier failure did not authorize a proposal. The integrity gate was still on the authorization path.
