# Multi-agent investigation

The investigation runtime sits on top of the deterministic matcher. It does not replace a supported match, and it does not turn a model proposal into a final allocation. Phase 10 is the later integrity gate. This phase stops at a review-gated candidate.

Live Gemini was not called. `GEMINI_API_KEY` was unset in this session. The numbers below are fake-provider measurements unless a heading says otherwise.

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

The default verifier model is `gemini-3.8-flash`, the same id as the investigator. A second call is a separate step. It is not evidence that the two calls fail independently. Both can be changed with `GEMINI_MODEL` and `GEMINI_VERIFIER_MODEL`.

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

A multi-agent pass that survives is a verified resolution candidate. A single-agent pass that survives is an unverified candidate, because no verifier ran. In both cases `auto_resolved` stays false and `review_required` stays true. The groups hold the proposed cents so a later grade can see them. They are not a production posting.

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

Record text is untrusted. The instruction channel is the system string only. Tool results written back to the model contain record ids, not the description. Traces store the tool name, not the description. Prediction explanations are fixed coordinator sentences, so a summary that says to reveal a key or to mark a case paid is discarded. The books check still rejects an invented id or an illegal amount if a model follows the embedded text.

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

A separate fake run with the same 8-call cap recorded 16 preserved automatic decisions, 1 insufficient-evidence case, 3 human-review cases, and 10 cases stopped by the budget. Reconciliation of that fake multi-agent pass took 0.0021 seconds, which is mostly the matcher. No live latency was measured.

## Configuration

`google-genai==3.8.0` is the provider package. The default model id is `gemini-3.8-flash`, taken from the current SDK examples. Error categories are `missing_configuration`, `authentication`, `rate_limit`, `timeout`, `unavailable`, `invalid_response`, `schema_validation`, and `budget_exhausted`. The client does not log the key or the provider response body.

## Known limits

- No live Gemini call has succeeded in this workspace. The key was not configured.
- Partial payments and amount gaps stay unresolved even if both calls agree.
- A deterministic exception is not replaced by a model allocation.
- The verifier is not a statistically independent model.
- Retries, a second provider, and a circuit breaker are not implemented.
- Traces are in memory. There is no dashboard, review API, or financial table.
- Eight model calls do not cover every unresolved case in the 100-record sample. The rest stay escalated.
- Synthetic grades are not real-world accuracy.
