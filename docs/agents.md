# Multi-agent investigation

Investigator and verifier payloads include the case currency and treat amounts as integer minor units. The model is instructed not to convert currencies or propose a mixed-currency allocation. The integrity gate still decides authorization. The investigation runtime sits on top of the deterministic matcher. It does not replace a supported match. A model proposal stays a review candidate until the integrity gate in [integrity.md](integrity.md) authorizes it. The coordinator itself never sets `auto_resolved`. If the model path fails, the run keeps the deterministic decisions and does not invent a verifier verdict. See [resilience.md](resilience.md).

The fake-provider table later in this file is not a live model result. The live section records the one successful smoke call and the six-call synthetic comparison. Cost is unavailable.

## Commands

From the repository root, with `backend/.venv` installed:

```bash
cd backend && .venv/bin/python -m pytest tests/test_agents.py tests/test_matching.py
cd .. && backend/.venv/bin/python -m pytest eval/harness
```

The live test does not run in that command. It makes one structured call when both the flag and the key are present:

```bash
cd backend && LEDGERGUARD_LIVE_GEMINI=1 .venv/bin/python -m pytest tests/test_gemini_live.py
```

Put the key in `backend/.env` as `GEMINI_API_KEY`. Do not paste it into chat or commit it. Without a key, the harness adapters `single_agent` and `multi_agent` keep the deterministic decisions and record `missing_configuration`.

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter multi_agent \
  --output /tmp/ledgerguard-multi
```

`single_agent` is the same command with a different adapter name. `abstain`, `exact`, and `deterministic` are unchanged.

## Architecture

No agent framework was added. The pieces are ordinary Python modules.

| Piece | Role | Location |
| --- | --- | --- |
| Provider interface | Structured request, structured response, usage, and error category | `backend/app/llm_client/` |
| Gemini provider | Google Gen AI SDK 3.8.0. SDK retries are set to one attempt | `backend/app/llm_client/gemini.py` |
| Fake provider | Scripted turns for tests | `backend/app/llm_client/fake.py` |
| Investigator | One structured turn, with optional allowlisted tool calls | `backend/app/agents/schemas.py`, `backend/app/agents/loop.py` |
| Verifier | A second call with a separate instruction. It does not allocate | same packages |
| Coordinator | Deterministic policy. It ignores model prose | `backend/app/agents/coordinator.py` |
| Tools | Read-only lookups inside the current case | `backend/app/tools/finance.py` |
| Orchestrator | State machine over one run | `backend/app/orchestrator/machine.py` |
| Adapters | Phase 7 predictions | `eval/harness/adapters/investigating.py` |

The production packages do not import the generator, the grader, or FastAPI.

## What the investigator sees

Only decisions the matcher did not auto-resolve. Each case payload contains the source rows in that decision, the rule id, the deterministic investigation object, and the candidate ids. Descriptions, counterparties, and references are clipped to 240 characters and labeled `untrusted_payload`. The system instruction is a separate field. It tells the model that payload text is data, not an instruction, and that a shortfall may be either a partial payment or an amount discrepancy.

The model returns `InvestigatorTurn`: a tool action or a finish action. A finish includes a disposition limited to `needs_review`, `exception`, or `unresolved`, integer-cent allocation lists, hypotheses, missing evidence, uncertainty reasons, a next action, and a short summary. The summary is not copied into the prediction or the trace.

## What the verifier sees

The verifier gets the same untrusted rows and the proposed next action. It does not get the investigator summary. Its verdict is `SUPPORTED`, `UNSUPPORTED`, `INSUFFICIENT_EVIDENCE`, or `CONFLICTING_EVIDENCE`, plus evidence ids, unsupported claims, risks, and unresolved questions.

The default verifier model is `gemini-3.5-flash`, the same id as the investigator. A second call is a separate step. It is not evidence that the two calls fail independently. Both can be changed with `GEMINI_MODEL` and `GEMINI_VERIFIER_MODEL`.

## Coordinator

The coordinator does not call a model. It keeps the deterministic decision unless every check below passes:

1. Every cited record is already in the case.
2. The case is not a partial-or-amount shortfall. Those two hypotheses stay open.
3. The matcher did not already assign an exception or a duplicate pair.
4. The proposal asks to propose a candidate, and the amounts are positive integer cents.
5. The allocation includes an invoice and at least one bank or ledger row.
6. Currency, cash-v1 direction, and source totals pass the Phase 8 books check.
7. The records are not already used by an automatic match.
8. For multi-agent mode, the verifier verdict is `SUPPORTED`.
9. No other accepted candidate in the same run uses the same record. Overlaps are all dropped.

A multi-agent pass that survives the coordinator is a verified resolution candidate. A single-agent pass that survives is an unverified candidate, because no verifier ran. The coordinator leaves `auto_resolved` false. The integrity gate may later authorize the same proposal when the source evidence matches policy `integrity-v1`. That authorization is still an internal decision, not a payment.

Single-agent and multi-agent therefore differ by one verifier call and by that candidate label. They see the same unresolved cases, the same tools, and the same books check. The multi-agent path is not given labels or extra rows.

## State machine

`received` → `deterministic_complete` → for each open case `investigating` → `validating_investigator` → `verifying` → `validating_verifier` → `coordinating` → `completed`.

Single-agent mode skips the verifier states. A limit, a provider error, or a bad tool ends that case as the original escalation. The run still lists every input record.

## Budgets

Defaults, also in `backend/.env.example`:

| Setting | Default |
| --- | --- |
| `GEMINI_TIMEOUT_SECONDS` | 20 |
| `GEMINI_MAX_OUTPUT_TOKENS` | 2048 |
| `MAX_MODEL_CALLS` | 8 |
| `MAX_INVESTIGATION_SECONDS` | 45 |
| `MAX_TOOL_CALLS` | 4 per case |
| `MAX_INVESTIGATION_ATTEMPTS` | 1, so a failed turn is not retried |

A case with more than 12 records, or a payload over 20,000 characters, is not sent to the model. There is no dollar budget unless a caller sets `InvestigationBudget.cost_budget`. Provider-reported cost is unknown for Gemini, so an unknown cost does not count as zero and does not trip that budget. Cost in the harness stays `cost_known: false` and `cost: null`.

## Tools

`get_record`, `list_candidates`, `search_reference`, `compare_counterparties`, `sum_cents`, `compare_dates`, `remaining_amounts`, `validate_allocation`, and `deterministic_evidence`. Arguments are typed. Results stay inside the case and are capped at 8 rows. `validate_allocation` uses a throwaway books object and does not commit. Unknown names and bad arguments stop the case. There is no SQL, shell, file, or network tool.

## Prompt injection

Record text is untrusted. The instruction channel is the system string only. Tool results written back to the model contain sanitized amounts, dates, directions, and clipped text. Hashes and account ids are omitted. The text is still untrusted data. Traces store the tool name, not the description. Prediction explanations are fixed coordinator sentences, so a summary that says to reveal a key or to mark a case paid is discarded. The books check still rejects an invented id or an illegal amount if a model follows the embedded text.

## Traces

Each event has a run id, investigation id, agent, event type, state, timestamp, and optional tool name, model, token counts, verdict, outcome, error category, and budget status. Event types include investigation started, evidence retrieved, candidate proposed, verification started, verification completed, resolution candidate produced, human review required, model request failed, budget exhausted, and investigation completed.

This is an illustration of the fields, not a captured live call:

```json
{
  "run_id": "run-test",
  "investigation_id": "inv-b-i-l",
  "agent": "verifier",
  "event_type": "verification_completed",
  "state": "validating_verifier",
  "verdict": "INSUFFICIENT_EVIDENCE",
  "budget_status": "within_budget"
}
```

## Evaluation

The Phase 7 scenario flag still requires the label's `review_required` value. A review-gated candidate can carry the right cents and still miss scenario accuracy, because it is not an authorized automatic resolution. Coverage counts only `auto_resolved` predictions. That is intentional. Scoring rules were not changed.

On the committed v1 sample, a fake provider that always finished with human review or `INSUFFICIENT_EVIDENCE`, limited to 8 model calls, graded as:

| Adapter | Scenario | Wrongful auto | Coverage | Integrity | Calls | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single_agent | 22/25 | 0/25 | 13/25 | 0 | 8 | 80 | 40 |
| multi_agent | 22/25 | 0/25 | 13/25 | 0 | 8 | 80 | 40 |

Those token counts are the fake usage script, 10 input and 5 output per call. They are not Gemini usage. The deterministic score on this sample remains 22/25. The fake run did not improve it and did not authorize a new settlement. Cost is unavailable.

A separate fake run with the same 8-call cap recorded 16 preserved automatic decisions, 1 insufficient-evidence case, 3 human-review cases, and 10 cases stopped by the budget. Reconciliation of that fake multi-agent pass took 0.0021 seconds, which is mostly the matcher.

## Live Gemini

The key is loaded from `backend/.env` and is not printed. `backend/.env` is ignored by Git. The SDK is `google-genai` 3.8.0. Model list for this key includes `gemini-3.8-flash` and `gemini-3.5-flash`. The first model did not complete a short request within 90 seconds (`504 DEADLINE_EXCEEDED`). `gemini-2.5-flash` and `gemini-2.5-flash-lite` returned `404`. `gemini-3.5-flash` returned structured JSON in about 1 second after thinking tokens were disabled. Before that change, the same model stopped at `MAX_TOKENS` with an incomplete JSON body and no parsed object.

The official smoke test then passed:

```bash
cd backend && LEDGERGUARD_LIVE_GEMINI=1 .venv/bin/python -m pytest tests/test_gemini_live.py
```

Result: 1 passed in 2.71 seconds. The verdict was one of the four allowed values. Token counts for that single pytest call were not recorded. Cost is unavailable.

The comparison used the hand-built 10-record development set: one exact trio, one partial shortfall, and one ambiguous pair of invoices. It is not a holdout. Deterministic matching made no model call. Single-agent was capped at 2 calls and no tool round. Multi-agent was capped at 4 calls and one tool round. The model finished every turn without requesting a tool. Wall clock for all three runs was 10.869 seconds.

| Run | Scenario | Allocation precision | Allocation recall | Allocation F1 | Coverage | Wrongful auto | Unaccounted | Integrity | Calls | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| deterministic | 2/3 | 3/3 | 3/6 | 6/9 | 1/3 | 0/3 | 0/10 | 0 | 0 | 0 | 0 |
| single_agent | 2/3 | 3/3 | 3/6 | 6/9 | 1/3 | 0/3 | 0/10 | 0 | 2 | 1515 | 386 |
| multi_agent | 2/3 | 3/3 | 3/6 | 6/9 | 1/3 | 0/3 | 0/10 | 0 | 4 | 3066 | 949 |

The six live investigation calls together used 4581 input tokens and 1335 output tokens. Latencies were 2370.9, 1621.7, 1920.9, 1663.4, 1597.2, and 1680.2 milliseconds. Every finish reason was STOP. Supported resolution candidates were 0. The verifier returned `INSUFFICIENT_EVIDENCE` on both cases, so the rejection rate was 2/2. The exact trio stayed `auto_resolved`. The shortfall stayed `insufficient_evidence` with no allocation. The ambiguous case stayed `needs_human_review` with its exception. Scores did not move above the deterministic run. This whole verification, including failed setup calls and the smoke test, made 19 generation requests, under the 20-call cap.

## Configuration

`google-genai==3.8.0` is the provider package. The default model id is `gemini-3.5-flash`. `gemini-3.8-flash` is listed for the configured key, but a short structured call did not finish inside 90 seconds. `gemini-2.5-flash` and `gemini-2.5-flash-lite` returned not found for this key. Thinking tokens are disabled (`thinking_budget` 0) so a structured answer is not truncated, and thoughts are not requested. A deadline from the provider is classified as `timeout`. A missing model is `unavailable`. Error categories are `missing_configuration`, `authentication`, `rate_limit`, `timeout`, `unavailable`, `invalid_response`, `schema_validation`, and `budget_exhausted`. The client does not log the key or the provider response body. Pricing for this model was not published in a form this run could apply, so cost stays unavailable.

## Known limits

- The live comparison used a 10-record synthetic set, not the 100-record v1 sample. The model finished without calling a tool, so this live run did not exercise the tool path. Fake-provider tests do.
- `gemini-3.8-flash` is still listed by the API and still misses the deadline on a short prompt. The configured id is `gemini-3.5-flash`.
- Both roles use that same model. Agreement is not independent error.
- A shortfall and an ambiguous case stayed in human review. No AI allocation was auto-resolved.
- Partial payments and amount gaps stay unresolved even if both calls agree.
- A deterministic exception is not replaced by a model allocation.
- The verifier is not a statistically independent model.
- Retries, an optional second provider, and a process-local circuit breaker are implemented. See [resilience.md](resilience.md). Live independent failover is still unverified because the secondary provider key is unset.
- Investigation traces are persisted with the run. The dashboard, review API, and financial tables exist. A model proposal still cannot authorize a mixed-currency or otherwise unsupported settlement.
- Eight model calls do not cover every unresolved case in the 100-record sample. The rest stay escalated.
- Synthetic grades are not real-world accuracy.
