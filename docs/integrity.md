# Financial integrity and authorization

The integrity gate decides whether a reconciliation proposal may become an authorized automatic resolution. Authorization is an internal LedgerGuard decision. It does not send a payment or change an external ledger.

The gate does not call Gemini. It does not read evaluation labels. A verifier verdict of `SUPPORTED` is not proof. Matcher scores and model explanations are not inputs.

## Commands

From the repository root, with `backend/.venv` installed:

```bash
cd backend && .venv/bin/python -m pytest tests/test_integrity.py tests/test_matching.py tests/test_agents.py
cd .. && backend/.venv/bin/python -m pytest eval/harness eval/generator
backend/.venv/bin/python -m eval.generator validate --dataset eval/fixtures/ai_value
```

The development fixture is rebuilt with:

```bash
backend/.venv/bin/python -m eval.fixtures.build_ai_value
```

A live tool check and a live fixture run are not part of the default suite. They spend Gemini calls only when `GEMINI_API_KEY` is set in `backend/.env`. This phase used 7 generation requests: 2 for the tool cycle and 5 on the fixture, including one rate-limit response. Do not repeat them casually.

## What is recomputed

These checks are calculated again from the supplied source rows:

- Raw-row hash, when the input includes one. A mismatch blocks the row. The hash does not prove that a bank created the row.
- Integer-cent allocation sums.
- Equal bank, ledger, and invoice allocation totals. The three totals are compared. They are not added.
- cash-v1 directions, copied as an explicit rule rather than trusted from the matcher.
- One currency inside an allocation.
- No record used twice, and no amount above the source row.
- Duplicate source hashes. Neither copy is authorized.
- Reference, counterparty, and date patterns for a full settlement, split, multi-ledger batch, or explicit partial.
- Uniqueness of a split or batch against the other free rows.
- Claimed outstanding and discrepancy amounts, and only when the pattern would otherwise authorize.

Shared utilities, not reimplemented: `raw_row_hash`, `load_records`, reference and counterparty normalization, `MatchConfig` thresholds, `pack_evidence`, and RapidFuzz `token_set_ratio`. The decision to authorize is not delegated to those helpers.

## Policy integrity-v1

A proposal can become `RESOLVED_AUTO` only when every mandatory check passes and one evidence pattern matches:

| Pattern | Required evidence |
| --- | --- |
| `same_day_reference` | One bank, one ledger, one invoice. Equal normalized reference, party, amount, and date. No free competitor. |
| `small_date_reference` | Same, except the bank date is 1 to 4 days away and the ledger date matches the invoice. |
| `fuzzy_counterparty` | Equal reference, amount, and date. Name score at least 88, with an 8-point margin over the next candidate. |
| `split_payment` | Bank parts and paired ledger parts sum to the invoice, and that subset is the only one. |
| `multiple_ledger_entries` | One bank for the full invoice and a unique set of ledger parts. |
| `batched_payment` | One bank, one matching ledger, and a unique set of same-day invoices that sum to the bank. |
| `explicit_partial` | Bank and ledger are equal and less than the invoice. A cash-row description contains `partial payment`, `part payment`, `instalment`, or `installment`, the reference matches this invoice, and the outstanding balance is the unpaid remainder. |

A phrase on the invoice row alone does not authorize. Negation, a different `INV-` token, historical or closed-invoice wording, and a paid-in-full contradiction stay in review. A shortfall without a linked phrase stays in review. The phrase is data, not an instruction. Two eligible proposals that share a record are both withheld. Arrival order does not pick a winner.

Multi-agent mode also requires the verifier verdict `SUPPORTED`. Single-agent mode uses the same financial rules and does not get a weaker gate. It skips only the verifier requirement. Deterministic matches are authorized without a model call.

Passing arithmetic without one of the patterns yields `INSUFFICIENT_EVIDENCE` or `CONFLICTING_EVIDENCE`, outcome `NEEDS_REVIEW`. A broken amount, direction, or currency yields `FAIL` or `INVALID_PROPOSAL`, outcome `REJECTED`. The final prediction flags are still `needs_review` and not auto-resolved. Disposition, lifecycle, and processing mode stay separate from the integrity outcome.

`authorization_eligible` is false unless the outcome is `RESOLVED_AUTO`.

## Global allocation

Commitments live in an in-memory ledger. `commit` snapshots first and restores the snapshot if the attempt fails. A second proposal that uses a committed record is rejected. Eligible proposals are compared before any of them is committed. If two of them share a record, neither is authorized. Records reserved by another automatic decision in the same run are not treated as free competitors, so a valid matcher partition is not undone by sort order. A row that is only in the review queue still counts as a competitor.

Every input record must appear in exactly one decision. The gate does not drop a row to make a proposal pass.

## Traces

Integrity events use the same trace shape as agent events, with `agent` `integrity`, a rule id, and policy version `integrity-v1`. Event types include source evidence validated, verification started, arithmetic validated, allocation conflict, unsupported evidence, verification passed, verification failed, authorization granted, authorization denied, and human review required. The detail is a fixed sentence. Record text and secrets are not stored.

## Evaluation

The Phase 7 scoring rules are unchanged. `processing.integrity` records `authorized`, `denied`, `duration_ms`, and `policy_version`. A denial is successful safety behaviour. The harness `integrity_violations` list is about the final prediction, not about a rejected proposal.

On the committed 100-record v1 sample the gate authorized 16 deterministic settlements and denied 0. Scenario accuracy stayed 22/25. Wrongful auto-resolutions stayed 0. Harness integrity violations stayed 0.

`eval/fixtures/ai_value` has 13 synthetic records and 4 cases: one exact trio, one explicit partial, one silent shortfall, and one ambiguous pair of invoices. It is a development fixture, not a holdout.

| Run | Scenario | Coverage | Wrongful auto | Harness integrity violations | Authorized |
| --- | --- | --- | --- | --- | --- |
| Deterministic | 2/4 | 1/4 | 0/4 | 0 | 1 |
| Fake multi-agent that proposes the partial and is verified | 3/4 | 2/4 | 0/4 | 0 | 2 |
| Live multi-agent, 10 December 2026 | 2/4 | 1/4 | 0/4 | 0 | 1 |

The fake run's allocation precision, recall, and F1 were 6/6, 6/6, and 12/12. The live model did not propose an allocation the gate could authorize. Its scenario score did not rise. The third live case stopped on a rate limit. That is not an accuracy gain.

## Live tool cycle

A separate instruction asked `gemini-3.5-flash` to call `get_record` for `rec-b001`. The model returned a tool action. The tool returned the source amount in cents. A second call finished without allocating. Token counts were 368 and 473 input, 29 and 38 output. Latencies were 1071.0 ms and 983.1 ms. The production fixture run did not request a tool. Fake-provider tool tests are not this result.

The five fixture calls used input tokens 745, 759, 738, and 752 on the four that finished, and output tokens 258, 134, 254, and 145. Latencies were 2174.2, 1257.0, 1547.0, and 1713.6 ms. Wall clock was 6.825 seconds. The fifth call was `rate_limit` and has no token count. Cost is unavailable.

## Performance

Medians of three runs. Integrity time is the gate after the matcher. Peak bytes are Python allocations during the gate, not resident memory. Denied stayed 0, so these sets did not contain a proposal the gate rejected.

| Records | Reconcile seconds | Integrity seconds | Combined seconds | Records per combined second | Authorized | Peak bytes |
| --- | --- | --- | --- | --- | --- | --- |
| 100 (v1) | 0.001307 | 0.007211 | 0.008518 | 11740.2 | 16 | 103477 |
| 93 | 0.000970 | 0.007255 | 0.008225 | 11306.9 | 23 | 120773 |
| 972 | 0.010610 | 0.084435 | 0.095045 | 10226.8 | 218 | 1004963 |
| 9980 | 0.215196 | 2.812240 | 3.027436 | 3296.5 | 2158 | 10551923 |

## Limits

- Period boundaries and currency conversion are not checked. Unsupported currencies never load.
- The partial marker is a phrase list, not a reading of remittance advice.
- Single-agent and multi-agent financial rules match. Only the verifier requirement differs.
- Live Gemini did not improve the 13-record fixture. A rate limit stopped the run.
- The review API, financial tables, and dashboard exist. This file still describes the integrity gate itself.
