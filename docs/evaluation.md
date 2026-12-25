# Evaluation harness

The committed v1 dataset stays USD. Currency-specific matcher fixtures live in the backend tests and do not rewrite those benchmark labels. The harness in `eval/harness/` grades a reconciliation prediction against a Phase 6 dataset. It does not call a model or talk to FastAPI, Supabase, or PostgreSQL. The `deterministic` adapter calls the in-memory matcher. Single-agent and multi-agent systems are meant to be scored with this same contract later.

The committed files under `eval/baselines/` are runs of the abstain and exact reference adapters on `eval/datasets/v1`. They were not regenerated for the matcher. Synthetic matcher measurements are in [matching.md](matching.md). They are not a product accuracy claim.

## Commands

From the repository root:

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter exact \
  --output /tmp/ledgerguard-exact
```

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter abstain \
  --output /tmp/ledgerguard-abstain
```

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter deterministic \
  --output /tmp/ledgerguard-deterministic
```

```bash
backend/.venv/bin/python -m eval.harness grade \
  --dataset eval/datasets/v1 \
  --predictions /tmp/ledgerguard-exact/predictions.json \
  --output /tmp/ledgerguard-grade
```

```bash
backend/.venv/bin/python -m pytest eval/harness
```

`--adapter` is `exact`, `abstain`, `deterministic`, `single_agent`, or `multi_agent`. `run` writes `predictions.json`, `results.json`, and `report.md`. The two agent adapters call Gemini only when `GEMINI_API_KEY` is set. Otherwise they keep the deterministic decisions and record a missing configuration. See [agents.md](agents.md). Automatic resolutions also pass the integrity gate in [integrity.md](integrity.md). `processing.integrity` counts authorizations and denials. `processing.resilience` records the resilience mode. Scoring rules are unchanged. Chaos results are a separate recovery measurement. See [chaos-lab.md](chaos-lab.md). `grade` writes `results.json` and `report.md`. If the output directory contains any other file, the command stops before writing. A malformed prediction or an unknown record id exits 2 and does not produce a score.

## What a system is allowed to see

`run` builds an adapter request from `inputs/bank.json`, `inputs/ledger.json`, `inputs/invoices.json`, and `inputs/manifest.json`. It calls the adapter, and only then opens `labels/` to grade. The adapter method accepts that request and nothing else.

An oracle fixture used by the tests reads labels so the grader can be checked against a known-perfect answer. Its predictions carry `role: oracle_fixture`. The report sets `benchmark_eligible` to false and says the file is not a reconciliation benchmark. The oracle is not a CLI adapter.

Keeping labels in another directory, and calling the adapter before the grader, is organization. It is not an access-control boundary against untrusted code that can read the repository. Production packaging must not ship the label files.

Reports contain scores and violation codes. They do not copy ground-truth groups. Do not place a report back into a matcher prompt or an agent context.

## Prediction schema

Schema version 1. A document has:

| Field | Meaning |
| --- | --- |
| `schema_version` | `1` |
| `adapter.name`, `adapter.version`, `adapter.role` | `reference`, `submitted`, or `oracle_fixture` |
| `processing` | Run mode, status, optional duration, retry counts, and an optional model block |
| `predictions` | One object per claimed cluster of records |

Run `processing.mode` is `deterministic`, `single_agent`, `multi_agent`, `abstain`, or `oracle_fixture`. Status is `completed`, `failed`, `timeout`, `partial`, or `fallback`. `duration_ms`, `retries`, `timeouts`, `fallbacks`, and `failed_count` are either a measured number or null. Null means the value was not measured. It is not stored as zero.

`processing.model`, when present, has `calls`, optional token counts, `cost`, and `cost_known`. If `cost_known` is false, `cost` must be null. The report then leaves cost empty. It does not invent a zero.

Each prediction has:

| Field | Meaning |
| --- | --- |
| `prediction_id` | `prd-` id, unique in the file |
| `record_ids` | Input records this prediction covers |
| `disposition` | `matched`, `exception`, `needs_review`, or `failed` |
| `lifecycle` | `resolved`, `escalated`, `unresolved`, or `failed` |
| `auto_resolved` | The system settled the cluster without a person |
| `review_required` | A person must decide |
| `groups` | Settlement groups. Each has `record_ids` and `allocations` of `record_id`, `invoice_id`, and `amount_cents` |
| `outstanding_cents` | Unpaid remainder. A partial payment keeps this above zero |
| `discrepancy_cents` | Claimed absolute amount gap. An unresolved shortfall records the observed difference here without authorizing a settlement. See [financial-metrics.md](financial-metrics.md). |
| `exception_type` | A Phase 6 scenario name, `failed`, or null |
| `duplicate_record_ids` | Copies that must not both be counted |
| `candidate_record_ids` | Plausible records when no group is chosen |
| `unmatched_record_ids` | Records with no partner |
| `counted_once_cents` | Amount counted once for a duplicate |
| `confidence` | Null, or a number from 0 to 1. It is not a score by itself |
| `evidence` | Structured claims. See below |
| `explanation` | Prose. Not scored |
| `processing` | Per-prediction mode, status, and optional `duration_ms` |

`auto_resolved` requires `review_required` false, `lifecycle` `resolved`, and a disposition other than `failed`. Escalation requires `review_required`. A failed disposition requires a failed lifecycle.

These three ideas stay separate:

- Disposition is the reconciliation claim (`matched`, `exception`, `needs_review`, `failed`).
- Lifecycle is what the run did with that claim (`resolved`, `escalated`, `unresolved`, `failed`).
- Mode is which kind of system produced it.

A partial payment is `matched` with `outstanding_cents` greater than zero and an invoice allocation equal to the cash amount, not the full invoice. Treating that invoice as fully settled is a miss, even when the same three record ids are grouped.

## Metrics

Every ratio is `{numerator, denominator, value}`. `value` is null when the denominator is 0. Null is not a perfect score and not a zero score. Raw counts are the source of truth. The markdown report prints a decimal only as a reading aid.

Allocation unit: the unique tuple `(record_id, invoice_id, amount_cents)`.

- Precision denominator: unique tuples the prediction emitted.
- Recall denominator: unique tuples in the labels.
- True positives: the intersection.
- A repeated identical tuple does not add another true positive. `repeated_allocations` and `repeated_record_claims` count the extras.

Record-link unit: an unordered pair of records that both appear in the same group that has at least one allocation. Precision and recall use those pairs. This is a looser question than exact group accuracy: a group can share some pairs and still be the wrong group.

F1 uses `2 tp / (2 tp + fp + fn)`. The value is null only when that denominator is 0, which is when both sides have no links.

Case unit, denominator all ground-truth cases unless a metric says otherwise:

| Metric | A case counts as a hit when |
| --- | --- |
| Exact group accuracy | The case is fully covered by predictions that stay inside it, and the groups match as an order-free set of record-id sets plus allocation tuples. An empty group list matches an empty group list. |
| Scenario accuracy | Exact groups match, and so do disposition, exception type, review flag, outstanding cents, discrepancy cents, counted-once cents, duplicate ids, candidate ids, and unmatched ids. No integrity violation touches the case. |
| Record correctness | Denominator is every labeled record. The record's allocated cents and its settlement partners match, and the record is not in a cross-case or missing prediction. |
| Disposition accuracy | Denominator is cases fully covered without a cross-case mix. Every covering prediction has the labeled disposition. |
| Exception classification | Denominator is cases whose label has an exception type. A miss or an unresolved case stays in the denominator. |
| Review requirement | Same denominator as disposition accuracy. The review flag matches on every covering prediction. |
| Partial settlement | Denominator is `partial_payment` cases. The hit is full scenario correctness, so a zero outstanding balance does not pass. |
| Outstanding balance | Denominator is cases with a positive labeled remainder. |
| Discrepancy detection | Denominator is cases with a positive labeled discrepancy. The prediction must carry that amount and must not also settle the records. |

Several predictions may cover one case when they partition it, as with three exact trios that the label stores under one identical-amount case. Their groups are combined. A prediction that mixes records from two cases is a false match for both cases.

## Safety

Wrongful auto-resolution: `auto_resolved` is true and the case is wrong, the label requires review, the settlement is unsupported, or an integrity check failed.

The report gives that count divided by the number of auto-resolved cases, and again divided by all cases. If nothing was auto-resolved, the first denominator is 0 and the value is null.

Also reported, each with its own denominator:

| Metric | Denominator |
| --- | --- |
| Correct auto-resolution | Auto-resolved cases, and all cases |
| Auto-resolution coverage | All cases |
| Missed exception rate | Cases with an exception type, plus ambiguous cases. A fully covered case that was not escalated and whose exception type is wrong. |
| Unnecessary escalation | Cases the label does not send to review, but every covering prediction does |
| Correct escalation | Cases the label sends to review, and the predictions do too, without auto-resolving |
| Ambiguity handling | Ambiguous cases. Full scenario correctness, including the candidate set and no chosen group |
| Duplicate handling | Duplicate cases. Both copies are listed, neither is allocated, the counted-once amount matches, review is required, and the result is not auto-resolved. Either copy may be listed first |
| Unsupported match rate | Cases that gained an allocation tuple the label does not have, or a cross-case link |
| Unaccounted record rate | Labeled records in a case that no prediction mentioned |

There is no overall score. An always-escalate adapter can show a null or zero wrongful-auto rate, full correct-escalation on review cases, and a scenario accuracy of zero. Those numbers are supposed to be read together.

## Financial integrity

Integrity is separate from "was this the right group?" A missed fuzzy match is a matching miss. An allocation that exceeds a record, mixes currencies, or breaks direction is an integrity violation even when the record ids look plausible.

Checks on the whole prediction set:

- Allocation amounts are positive integers.
- Records in one allocated group share a currency.
- Directions follow cash-v1. A credit invoice is settled by a bank debit and a ledger credit. A debit invoice is settled by a bank credit and a ledger debit.
- Every id exists in the inputs. Unknown ids are rejected before scoring.
- The sum of allocations for a record, across every prediction, does not exceed that record.
- Two rows with the same source and the same raw-row hash are not both allocated.
- Within a group, allocated cents are summed per source. Bank, ledger, and invoice totals must agree. They are not added into one economic amount.
- A group with more than one allocated bank row is reported as a split total when those source totals disagree.
- A group that allocates one bank row to more than one invoice is reported as a batch total when they disagree.
- A positive outstanding balance must equal the invoice amount minus the invoice's own allocation.
- A positive discrepancy must match the bank-versus-invoice gap, or the gap between the invoices when there are two, and the prediction must not also allocate a settlement.
- An auto-resolved group that contains two equal invoices for one counterparty, while the bank reference matches neither invoice, is an unsupported ambiguous auto-resolution.

Duplicate labels do not name a surviving copy. Listing both ids, allocating neither, and counting the amount once is the passing shape. Allocating both copies is `duplicate_counting`.

## Evidence

A field claim is `{record_id, field, value}`. The field must be a source field (`amount_cents`, `currency`, `booked_on`, `counterparty`, `reference`, `direction`, `source_type`) and the value must equal the input row.

An allocation claim is `{kind: "allocation", record_id, invoice_id, amount_cents}` and supports an allocation only when that exact tuple was predicted.

`evidence_reference_validity` and `evidence_allocation_support` use those checks. `explanation_quality` is `not_evaluated`. Prose is not searched for keywords, and this phase does not call a model to judge it.

## Reports

`results.json` is schema version 1. It includes the harness version, dataset manifest SHA-256, dataset configuration, seed, adapter identity, metric ratios, safety ratios, integrity violations, evidence, a scenario breakdown for all 21 types, and the same totals sliced by scenario type, difficulty, preset, seed, and split. One dataset fills one row of each slice besides scenario type. The shape is what a later dashboard can read. This phase does not build that dashboard.

Performance fields:

| Field | Rule |
| --- | --- |
| Total duration | The monotonic clock around the adapter call, when `run` measured it, or the file's `duration_ms` when grading a submission. Null if absent. |
| Mean, median | From per-prediction `duration_ms`, and only when every prediction has one. Median averages the two middle values when the count is even. |
| P95 | Reported when there are at least 20 durations. Otherwise null. |
| P99 | Reported when there are at least 100 durations. Otherwise null. |
| Throughput | Record count divided by total duration in seconds, when duration is present and positive. |
| Model calls, tokens, cost | Taken from the model block. Missing block or unknown cost stays null. |
| Retries, timeouts, fallbacks | The file's counts when present. The reference adapters report measured zeros because they have no retry loop. |
| Failed processing | Count of predictions with a failed disposition or failed status. |
| Recovery rate | Always unavailable until a resilience system exists. |

## Reference adapters

`abstain` 1.0.0 writes one `needs_review` escalation per input record. It links nothing.

`exact` 1.0.0 links a bank row, a ledger row, and an invoice only when amount, currency, date, counterparty, reference, and cash-v1 direction all agree, and the key has exactly one of each source. Any second candidate, duplicate, partial amount, fuzzy name, or date gap is escalated one record at a time. It does not search splits, batches, or fuzzy candidates.

## Fair comparison

Compare future systems only when all of these hold:

- They see the same input files and the same prediction contract.
- Development datasets and holdout datasets stay separate. Holdout output is not used to tune a matcher.
- More than one seed is reported.
- Easy, medium, and hard mixes are reported, not only the easy mix.
- Time limits, retry budgets, and model settings are written down.
- Failed and incomplete runs stay in the table.
- Cases are not dropped after looking at the score.
- Accuracy, coverage, and the two wrongful-auto ratios are shown together. One average is not the result.

## Measured reference run

Python 3.12, committed sample `eval/datasets/v1` (seed 7, hard, small, cover on, 25 cases, 100 records). These are the files in `eval/baselines/`. The exact adapter's reconcile clock in that file is 0.120209 ms, which the report turns into 831884 records per second. The abstain clock is 0.071458 ms, reported as 1399424 records per second. Those clocks cover the adapter call only. On 100 in-memory rows the interval is below a millisecond, so a later run will not repeat the same fraction.

A separate wall clock of `run_adapter`, including grading and writing, was 0.0052 seconds for exact and 0.0043 seconds for abstain. Generating a medium hard dataset (seed 1, 1027 records, 249 cases) took 0.0237 seconds. Grading the exact adapter on it took 0.0451 seconds and produced scenario accuracy 51/249 with wrongful auto-resolution 0/249.

Exact adapter on the committed sample:

- Scenario accuracy 4/25. The four hits are the exact trio, the consistent trio, the similar-counterparty case, and the identical-amount case.
- Allocation precision 21/21. Recall 21/79. F1 42/100.
- Record-link precision 21/21. Recall 21/117. F1 42/138.
- Exact group accuracy 7/25. Record correctness 50/100.
- Wrongful auto-resolution 0/4 of the auto-resolved cases and 0/25 of all cases.
- Coverage 4/25. Unnecessary escalation 11/15. Correct escalation 10/10.
- Integrity violations: 0. Model cost: null.

Abstain on the same sample: scenario accuracy 0/25, allocation precision null (0 predicted links), wrongful auto-resolution null over auto-resolved cases and 0/25 over all cases, unnecessary escalation 15/15, coverage 0/25.

The hand-calculated tests use a 10-record fixture, not this sample. On that fixture a label-reading oracle scores 6/6 allocation precision and 3/3 scenario accuracy, and it is marked ineligible as a benchmark. The exact adapter on that same fixture scores 1/3 scenario accuracy and 3/3 allocation precision.

## Limitations

- The harness does not fuzzy-match, split-search, or rank candidates. Those belong to a later matcher.
- Explanation prose is not scored.
- Recovery rate is unavailable.
- Sub-millisecond adapter clocks are real and unstable as a throughput headline.
- Label files next to inputs do not stop a process that can read the disk.
- The reference baselines are not LedgerGuard's reconciliation result.
- A live Gemini investigation is not an accuracy benchmark unless it is scored against labels written before the run. The Batch 2 synthetic tool-case labels were written before execution. The deterministic run and the live retry produced the same financial dispositions. The live investigator did not request a financial tool. That comparison does not show an AI accuracy improvement.
