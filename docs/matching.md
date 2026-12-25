# Deterministic reconciliation

The matcher in `backend/app/matching/` settles bank, ledger, and invoice records with integer minor-unit arithmetic. It does not call a model, open PostgreSQL, or read evaluation labels. Matching never joins two currencies. Uncertain cases are escalated. Investigation of those cases is described in [agents.md](agents.md) and is not part of this matcher.

Measured numbers in this file come from one local session on 9 December 2026. They describe synthetic datasets only. They are not a claim about real bank files.

## Commands

From the repository root, with `backend/.venv` installed:

```bash
cd backend && .venv/bin/python -m pytest tests/test_matching.py
cd .. && backend/.venv/bin/python -m pytest eval/generator eval/harness
```

Grade the committed 100-record development sample:

```bash
backend/.venv/bin/python -m eval.harness run \
  --dataset eval/datasets/v1 \
  --adapter deterministic \
  --output /tmp/ledgerguard-deterministic
```

`exact` and `abstain` stay available and are unchanged as reference baselines. Generate extra development sets when you need them. Do not use `holdout` to tune the matcher.

```bash
backend/.venv/bin/python -m eval.generator generate \
  --seed 23 --difficulty hard --preset medium --split development --cover-scenarios \
  --output /tmp/ledgerguard-hard-medium
backend/.venv/bin/python -m eval.harness run \
  --dataset /tmp/ledgerguard-hard-medium \
  --adapter deterministic \
  --output /tmp/ledgerguard-hard-medium-grade
```

Presets target about 100, 1,000, and 10,000 records. The generator draws a scenario count, so the exact record count varies.

## Pipeline

The public function is `reconcile(bank, ledger, invoices, config=None)`. Malformed input raises `MatchInputError` and lists the field, record id, and reason. A successful run returns decisions, investigations, and counters.

Execution order:

1. Validate ids, positive integer cents, currency, direction, ISO dates, source type, required text, and the raw-row hash.
2. Normalize counterparty and reference text. The original amount, direction, currency, and source strings stay on the record.
3. Mark exact duplicate bank or ledger rows before any settlement is chosen.
4. Build indexes on currency plus source plus normalized reference, amount, or normalized counterparty.
5. Commit unique exact trios, then unique small-date trios.
6. Commit unique fuzzy-counterparty trios that already share a normalized reference.
7. Search unique split payments, multiple ledger lines, and batched invoices.
8. Classify supported exceptions: date gaps, ambiguous invoices, conflicting references, and a missing source.
9. Escalate a cash-versus-invoice shortfall without choosing partial payment or amount discrepancy. The observed shortfall is stored in `discrepancy_cents`. Outstanding stays unconfirmed.
10. Escalate a unique cash overpayment with the observed overage. Nothing is allocated.
11. Escalate every remaining record.

A later stage cannot commit a record an earlier stage already consumed. If two proposals in the same stage share a record, neither is committed. Those records are held out of later automatic stages and escalated. Failed allocation checks do not change the committed balances: `Books.commit` returns false and leaves the previous snapshot in place.

Decisions are sorted by record id. The same records and the same `MatchConfig` produce the same decisions after the input lists are reordered. Timing fields are not part of that comparison.

## Normalization

`normalize_counterparty` uppercases text, replaces punctuation with spaces, collapses whitespace, and drops a trailing `LLC`, `INC`, `LTD`, `CO`, `COMPANY`, `CORP`, or `CORPORATION`. `normalize_reference` uppercases and removes characters that are not letters or digits.

Collisions are expected. `Brindle Paper Co` and `Brindle Paper Company` both become `BRINDLE PAPER`. `INV-10001`, `INV 10001`, and `INV10001` all become `INV10001`. Equal normalized text is not identity. An automatic match still needs a compatible amount, currency, direction, and a unique candidate. A shared normalized name with two different references is not a match.

Dates are accepted only as ISO dates. The engine does not rewrite `02/01/2026` into another date.

## What is resolved automatically

Automatic resolution requires one supported solution. Similarity scores do not override a failed amount, currency, direction, or allocation check. `confidence` on a prediction stays null. A token-set ratio is a heuristic, not a probability.

| Rule | When it commits |
| --- | --- |
| `exact_trio` | One bank, one ledger, and one invoice share currency, amount, normalized reference, normalized counterparty, date, and cash-v1 direction. |
| `normalized_reference` | The same trio, when the original reference strings differ and the normalized references do not. |
| `small_date` | The same trio, except the bank date is 1 to 4 days away. The default window is 4 days. |
| `fuzzy_counterparty` | The normalized references, amounts, currency, date, and directions agree, and `token_set_ratio` on the normalized names is at least 88. A second candidate within 8 points blocks the match. RapidFuzz 3.14.7 supplies the ratio. |
| `split_payment` | Two to four bank parts, each with one ledger line of the same amount and date, sum to one invoice. The subset is the only subset that sums. |
| `batched_payment` | One bank row and one ledger row equal two to four invoices of the same counterparty on the same date. The invoice subset is unique. |
| `multiple_ledger_entries` | One bank row equals the invoice, and one unique subset of smaller ledger lines sums to that amount. |

cash-v1 is the Phase 6 convention. A credit invoice is settled by a bank debit and a ledger credit. A debit invoice is settled by a bank credit and a ledger debit. Bank, ledger, and invoice amounts describe one settlement. They are not added together.

Subset search stops at 4 records, 8 candidates, and 500 combinations. If the candidate list or the check budget is exceeded, or more than one subset sums, nothing from that cluster is auto-resolved.

## What is not resolved automatically

These shapes are reported and left for review.

| Rule | Result |
| --- | --- |
| `duplicate_bank`, `duplicate_ledger` | Two cash rows share a raw-row hash. Neither copy is allocated. The other sources are allocated once, and `counted_once_cents` is that amount. A larger cluster, or a cluster without a unique counterpart, is escalated and no survivor is chosen. |
| `missing_bank`, `missing_ledger`, `missing_invoice` | The two present rows agree, and no row of the absent source carries that normalized reference. No partner row is invented. |
| `date_discrepancy` | The trio is otherwise exact and the bank date is 5 to 40 days away. No amount is allocated. A wider gap is escalated without this label. |
| `ambiguous` | A bank and ledger share a reference that matches none of two or more equal invoices. |
| `conflicting_evidence` | The bank amount matches one invoice and the bank reference matches another. The discrepancy is the absolute gap between those invoice amounts. |
| `partial_or_amount_discrepancy` | Cash is less than the invoice, with the same reference, counterparty, date, and compatible directions. That shape is both a partial payment and an amount gap. The engine keeps both hypotheses and allocates nothing. `discrepancy_cents` is the observed shortfall. `outstanding_cents` stays 0 because outstanding is not confirmed. |
| `amount_overpayment` | Cash is greater than the invoice on an otherwise unique trio. The observed overage is stored in `discrepancy_cents`. Nothing is allocated. |
| `unresolved` | No supported settlement or confirmed exception. The record is not labeled unmatched. Absence of a candidate is not proof that the row is unrelated. |

A repeated payment with the same amount and a different reference or date is not a duplicate. It can match its own invoice.

## Allocation

One `Books` object tracks the whole run. A commit is refused when any of these is true:

- The record was already consumed.
- An allocation is larger than the remaining cents.
- An allocation names a record outside the group.
- The allocated bank, ledger, and invoice totals disagree.
- Currencies differ.
- Directions do not follow cash-v1.
- The same source row would be allocated twice.

Duplicate copies are consumed with a zero allocation so they cannot be paid again. Outstanding balances are not invented for the partial-or-gap escalation. That case has no allocation, so its outstanding cents stay 0 in the prediction. The observed cash-versus-invoice difference is still recorded as `discrepancy_cents`. Reporting definitions are in [financial-metrics.md](financial-metrics.md).

## Evidence and investigations

Every decision carries source-field evidence for `amount_cents`, `currency`, `booked_on`, `counterparty`, `reference`, `direction`, and `source_type`, plus an `allocation` evidence entry for each allocation. Values are copied from the source row. The explanation names the rule id and the rows. It does not add a fact that is not in those rows.

The following block is an illustration of the shape, not a measured dataset row:

```json
{
  "rule_id": "exact_trio",
  "evidence": [
    {"field": "amount_cents", "record_id": "b", "value": 10000},
    {"kind": "allocation", "record_id": "b", "invoice_id": "i", "amount_cents": 10000}
  ],
  "explanation": "Rule exact_trio. bank_statement b 10000 cents debit 2026-02-01 INV-1."
}
```

The matcher does not call Gemini. The later investigation runtime reads this object. See [agents.md](agents.md). A later reconciliation of the same dataset is a fresh run. Human authorizations stay on the historical run and are not copied forward. If those authorizations exist, a new run requires an explicit confirmation. The illustration below is the partial-or-gap shape:

```json
{
  "investigation_type": "partial_or_amount_discrepancy",
  "record_ids": ["b", "i", "l"],
  "candidate_record_ids": ["b", "i", "l"],
  "reasons": ["Cash and the invoice differ. The engine does not choose a partial payment or an amount discrepancy."],
  "hypotheses": [
    {"rule_id": "partial_payment", "outstanding_cents": 60000, "allocated_cents": 40000},
    {"rule_id": "amount_discrepancy", "discrepancy_cents": 60000}
  ],
  "remaining_available_cents": {"b": 40000, "l": 40000, "i": 100000}
}
```

`eval/harness/adapters/deterministic.py` copies decisions into the Phase 7 prediction schema. The adapter sees input records only. Scoring rules in the harness were not changed for this matcher.

## Configuration

`MatchConfig` defaults:

| Setting | Default | Effect |
| --- | --- | --- |
| `currencies` | `USD`, `INR`, `EUR`, `GBP`, `AED`, `SGD`, `CAD`, `AUD` | Any other currency is rejected at validation. Matching never joins two currencies. |
| `date_window_days` | 4 | Auto small-date matches, and the split search window. |
| `date_exception_max_days` | 40 | Upper bound for a date-discrepancy exception. |
| `party_threshold` | 88 | Minimum `token_set_ratio` for a fuzzy counterparty. |
| `party_margin` | 8 | Minimum gap versus the next fuzzy candidate. |
| `max_subset_size` | 4 | Largest split, batch, or ledger subset. |
| `max_subset_candidates` | 8 | Larger candidate lists are not searched. |
| `max_subset_checks` | 500 | Search stops and escalates after this many combinations. |

## Measured synthetic results

The harness graded each run. Reconciliation time is the adapter call. Grading time is `grade_dataset` afterward. Throughput is record count divided by the reconciliation seconds. Peak bytes are `tracemalloc` during that adapter call, not process RSS. Candidate lookups are index probes, not pairwise comparisons. The three v1 repeats used the committed sample. The other rows were generated with `--split development` and `--cover-scenarios`. Holdout was not used.

Wrongful automatic resolution was 0 on every run below. Integrity violations were 0. Unaccounted records were 0. Search-budget exhaustion was 0. Search-limit escalations were 0.

### Committed v1 sample, 100 records, 25 cases

The deterministic adapter was run three times. Scores did not change. Reconciliation seconds were 0.007794, 0.006035, and 0.006098. Grading seconds were 0.002705, 0.002408, and 0.002268. Peak traced memory was 327526, 286942, and 286862 bytes. The first peak includes more allocator warmup. Index probes: 269. Subset checks: 24. Auto-resolved decisions: 16. Escalated decisions: 14.

| Metric | Deterministic | Exact baseline | Abstain baseline |
| --- | --- | --- | --- |
| Scenario accuracy | 22/25 | 4/25 | 0/25 |
| Allocation precision | 76/76 | 21/21 | 0/0 |
| Allocation recall | 76/79 | 21/79 | 0/79 |
| Allocation F1 | 152/155 | 42/100 | 0/79 |
| Record-link precision | 114/114 | 21/21 | 0/0 |
| Record-link recall | 114/117 | 21/117 | 0/117 |
| Record-link F1 | 228/231 | 42/138 | 0/117 |
| Exact group | 23/25 | 7/25 | 3/25 |
| Record correctness | 97/100 | 50/100 | 29/100 |
| Exception classification | 9/11 | 0/11 | 0/11 |
| Auto-resolution coverage | 13/25 | 4/25 | 0/25 |
| Wrongful auto / all cases | 0/25 | 0/25 | 0/25 |
| Ambiguity handling | 1/1 | 0/1 | 0/1 |
| Duplicate handling | 2/2 | 0/2 | 0/2 |
| Partial settlement | 0/1 | 0/1 | 0/1 |
| Discrepancy detection | 1/2 | 0/2 | 0/2 |
| Integrity violations | 0 | 0 | 0 |
| Reconciliation seconds | 0.006098 median of 3 | 0.000660 | 0.000400 |
| Grading seconds | 0.002408 median of 3 | 0.002141 | 0.002097 |

The exact and abstain times are from this same session, not the clocks stored in `eval/baselines/`. Those committed files were not regenerated.

v1 scenario results for the deterministic adapter: 1/1 exact, fuzzy counterparty, fuzzy reference, small date, consistent trio, similar counterparty, identical amounts, duplicate bank, duplicate ledger, missing bank, missing invoice, date discrepancy, ambiguous, and conflicting evidence. 2/2 split, batched payment, and multiple ledger entries. 2/2 missing ledger. 0/1 partial payment, amount discrepancy, and unmatched. Those three misses are the safety policy above, not a silent wrong settlement.

### Additional development sets

| Seed | Difficulty | Preset | Records | Cases | Deterministic scenario | Exact scenario | Abstain scenario | Deterministic reconcile s | Grade s | Records/s | Peak bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 11 | hard | small | 96 | 25 | 22/25 | 6/25 | 0/25 | 0.005757 | 0.002260 | 16675.595 | 275282 |
| 12 | hard | small | 106 | 25 | 22/25 | 6/25 | 0/25 | 0.006066 | 0.002351 | 17475.047 | 299930 |
| 13 | easy | small | 117 | 33 | 30/33 | 10/33 | 0/33 | 0.006887 | 0.002604 | 16987.912 | 337448 |
| 21 | easy | medium | 1017 | 333 | 330/333 | 217/333 | 0/333 | 0.059405 | 0.032098 | 17119.807 | 3232787 |
| 22 | medium | medium | 1019 | 279 | 274/279 | 66/279 | 0/279 | 0.060730 | 0.028081 | 16779.095 | 2880604 |
| 23 | hard | medium | 1013 | 249 | 217/249 | 59/249 | 0/249 | 0.062628 | 0.026030 | 16175.003 | 2854189 |
| 31 | hard | large | 9972 | 2494 | 2149/2494 | 599/2494 | not run | 0.826658 | 1.267117 | 12063.029 | 28744386 |

On the large run the exact adapter reconciled in 0.075174 seconds and graded in 2.283459 seconds. Abstain was not repeated at that size. Seed 31 subset checks were 2270, index probes 25161, auto-resolved decisions 1813, escalated decisions 1272. No run exhausted the subset budget.

Seed 22 multiple-ledger scenario accuracy was 13/15. The other measured multiple-ledger groups in this session were fully correct, including 108/108 on the large set. Wrongful auto-resolution on seed 22 was still 0/279. Those two cases were not separately unpacked.

Partial settlement accuracy stayed 0 on every set because that class is not auto-resolved. Duplicate handling was 2/2, 32/32, 19/19, and 161/161 on the sets that reported it. Ambiguous cases in these runs were classified without an automatic settlement.

## Known limits

- Partial payments and amount gaps are escalated together. Coverage is lower on purpose.
- Completely unmatched rows are escalated one record at a time. They are not given the unmatched label.
- A date gap wider than 40 days is not called a date discrepancy.
- Fuzzy matching will not cross different references, and it will not accept a name below the token-set threshold.
- Batch auto-resolution requires the same date on the bank row and the invoices.
- Subset search is capped. A larger genuine group is escalated.
- The engine is in memory. It does not store runs, serve an HTTP route, or check a second model.
- These scores are synthetic. They are not real-world financial accuracy.
