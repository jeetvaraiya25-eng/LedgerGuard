# Synthetic datasets

The generator in `eval/generator/` builds fictional bank statements, accounting ledgers, and invoices, plus a separate ground-truth file. It is the input for a future reconciliation engine and evaluation harness. It does not match records, grade a system, call a model, or talk to FastAPI, Supabase, or PostgreSQL.

The records are synthetic. They are not an OFX, BAI, CAMT, or other bank format, and they are not a measurement of real-world reconciliation accuracy.

## Run it

From the repository root, with the backend virtual environment:

```bash
backend/.venv/bin/python -m eval.generator generate \
  --preset small \
  --difficulty hard \
  --seed 7 \
  --split development \
  --cover-scenarios \
  --output eval/datasets/v1
```

```bash
backend/.venv/bin/python -m eval.generator validate --dataset eval/datasets/v1
```

```bash
backend/.venv/bin/python -m pytest eval/generator
```

Choose the size with `--preset small`, `--preset medium`, or `--preset large`, or with `--scenarios N`. Pass one of those, not both. `--difficulty` is `easy`, `medium`, or `hard`. `--seed` is a non-negative integer. `--split` is `development` or `holdout`. `--output` is the dataset directory.

A large example that should stay outside the repository:

```bash
backend/.venv/bin/python -m eval.generator generate \
  --preset large \
  --difficulty hard \
  --seed 1 \
  --split development \
  --output /tmp/ledgerguard-large
```

Holdout data is reserved for a final evaluation. Generate it outside the repository and do not use it to tune a future matcher:

```bash
backend/.venv/bin/python -m eval.generator generate \
  --preset medium \
  --difficulty hard \
  --seed 1 \
  --split holdout \
  --output /tmp/ledgerguard-holdout
```

Invalid settings and a failed validation exit with status 2. The generator writes only these paths, and only through a temporary file that then replaces the destination:

- `inputs/bank.json`
- `inputs/ledger.json`
- `inputs/invoices.json`
- `inputs/manifest.json`
- `labels/labels.json`
- `labels/manifest.json`

If the output directory contains any other file, generation stops before writing. Regenerating the same directory replaces those six files.

## Amounts and settlement

Amounts are positive integer cents. There is no floating-point money. `direction` carries the accounting sign: `debit` or `credit`. Phase 6 emits `USD` only. The `currency` field is present so a later currency can be added without changing the record shape.

Sign convention `cash-v1`:

| Document | Payable, cash leaving | Receivable, cash arriving |
| --- | --- | --- |
| Invoice | `credit` — supplier invoice received | `debit` — customer invoice issued |
| Bank | `debit` — cash withdrawal | `credit` — cash deposit |
| Ledger | `credit` — cash disbursement | `debit` — cash receipt |

A payable invoice is settled by bank debits and ledger credits whose allocated cents equal the settled portion. A receivable invoice is settled by bank credits and ledger debits. The committed sample's exact case is a payable. Its consistent-trio cases are receivables. Other matched cases choose a direction where the builder says so.

An allocation is the number of cents of one record applied to one invoice. A record that settles several invoices has one allocation per invoice. The allocations for a record must not add up to more than that record's amount. Duplicate copies are not allocated, so they do not increase the reconciled total.

## Record schema

Schema version 1. Each source file is JSON with `schema_version`, `source_type`, and `records`. A record has:

| Field | Meaning |
| --- | --- |
| `record_id` | Opaque id, `rec-` plus 12 hexadecimal characters. It does not encode the scenario. |
| `source_type` | `bank_statement`, `ledger`, or `invoice`. |
| `amount_cents` | Positive integer. |
| `currency` | `USD` in this version. |
| `booked_on` | ISO date. |
| `counterparty` | Fictional name. |
| `reference` | Fictional `INV-` or `PAY-` token. |
| `description` | Fixed wording for that source and direction. It does not name the scenario. |
| `direction` | `debit` or `credit`. |
| `account_id` | `SYN-` plus eight digits on bank rows. `null` on ledger and invoice rows. One account id is shared by the dataset. |
| `raw_row_hash` | SHA-256 of the financial fields above, excluding `record_id` and the hash itself. The hashed JSON is compact, with sorted keys. |

Dates start at 2026-01-06 and fall in a synthetic window. They are not a statement period from a bank.

Input files and `inputs/manifest.json` contain records, counts, the seed, and the generator settings. They do not contain scenario ids, dispositions, or expected links. Source rows are shuffled with a Fisher-Yates pass that uses `random.Random.randrange`, so file order is not the order the cases were built.

## Ground truth

`labels/labels.json` is the hidden answer key. A future reconciliation agent should receive the `inputs/` records only. Keeping labels in another directory is organization, not an access-control boundary. Do not put this file in a prompt, a public API response, or a runtime the matcher can read.

Each case has:

| Field | Meaning |
| --- | --- |
| `scenario_id` | `scn-` id. Labels only. |
| `scenario_type` | One of the types below. |
| `disposition` | `matched`, `exception`, or `needs_review`. |
| `groups` | Accepted settlements. Each group has a `grp-` id, member record ids, and allocations. |
| `outstanding_cents` | Unpaid invoice remainder. Zero except for a partial payment. |
| `discrepancy_cents` | Absolute amount gap the label is asserting. |
| `exception_type` | The scenario type when the case is an exception or needs review. `null` when it is a clean match. |
| `candidate_record_ids` | Plausible records when no single settlement is justified. |
| `duplicate_record_ids` | The two identical copies. The label does not pick a survivor. |
| `counted_once_cents` | The amount that may be reconciled once for a duplicate. |
| `unmatched_record_ids` | Records with no partner. |
| `date_gap_days` | Absolute day gap when the scenario is about dates. |
| `review_required` | Whether a person must decide. |

Ambiguous and conflicting cases have an empty `groups` list. The label does not choose a winner.

`labels/manifest.json` repeats the generator version, schema version, seed, configuration, and counts, and it hashes the three input files plus `labels/labels.json`. `inputs/manifest.json` hashes only the three input files. Neither manifest has a timestamp.

## Scenarios

The accepted date window is 5 days. A smaller gap can still be a match. A larger gap is a date discrepancy and is not given a settlement.

| Type | What is generated | Disposition | Review |
| --- | --- | --- | --- |
| `exact_one_to_one` | Bank, ledger, and one payable invoice share amount, date, counterparty, and reference. | `matched` | No |
| `fuzzy_counterparty` | Same reference and amount. The bank name is a shortened or expanded form of the invoice name. | `matched` | No |
| `fuzzy_reference` | Same counterparty and amount. The bank and ledger references are spacing or hyphen variants of the invoice reference. | `matched` | No |
| `small_date_difference` | Same amount, counterparty, and reference. The bank date is 1 to 4 days after the invoice. | `matched` | No |
| `consistent_trio` | Bank, ledger, and one receivable invoice agree on amount, date, counterparty, and reference. | `matched` | No |
| `split_payment` | Three unequal bank debits and three matching ledger credits, posted on the invoice date and the next two days, sum to one payable invoice. They share its reference. | `matched` | No |
| `batched_payment` | One bank debit and one ledger credit equal three payable invoices. The cash records are split into an explicit allocation per invoice. | `matched` | No |
| `multiple_ledger_entries` | One bank row and one invoice, with three ledger lines that sum to the same amount and share the reference. | `matched` | No |
| `partial_payment` | Bank and ledger agree with each other and with the invoice reference, and both are smaller than the invoice. `outstanding_cents` is the unpaid remainder. | `matched` | No. The remainder is explicit, so the label does not ask a person to invent a match. |
| `similar_counterparty` | Two separate exact payable trios. The names look alike and the groups must not be crossed. | `matched` | No |
| `identical_amounts` | Three receivable trios share one amount and use different counterparties and references. | `matched` | No |
| `duplicate_bank` | Two bank rows are identical, including the raw-row hash. The ledger and invoice are allocated once. Neither bank copy is allocated. | `exception` | Yes. No surviving copy is chosen. |
| `duplicate_ledger` | Same rule for two identical ledger rows. | `exception` | Yes |
| `missing_bank` | Ledger and invoice only. No bank row is invented. | `exception` | Yes |
| `missing_ledger` | Bank and invoice only. | `exception` | Yes |
| `missing_invoice` | Bank and ledger only. | `exception` | Yes |
| `amount_discrepancy` | Same reference, counterparty, and date. The invoice is larger than the cash records by `discrepancy_cents`. No allocation is written. | `exception` | Yes |
| `date_discrepancy` | Same amount, counterparty, and reference. The bank is 12 to 40 days after the invoice, outside the 5-day window. No allocation is written. | `exception` | Yes |
| `ambiguous` | One bank row and one ledger row share a `PAY-` reference and an amount. Two invoices for that counterparty have the same amount and different `INV-` references. The payment reference matches neither invoice. | `needs_review` | Yes. No group is chosen. |
| `unmatched` | One bank row, one ledger row, and one invoice with different counterparties, amounts, dates, and references. | `exception` | No. There is no plausible link to review. |
| `conflicting_evidence` | The bank amount equals invoice A, but the bank reference is invoice B. The ledger amount and reference agree with invoice A. Invoice B is larger. `discrepancy_cents` is the gap between the invoices. | `needs_review` | Yes. No group is chosen. |

A case is not forced into a match when the references, amounts, or dates disagree in the ways above.

## Difficulty

Weights change which situations are drawn. They are not a record-count dial. Each column sums to 100.

| Scenario | Easy | Medium | Hard |
| --- | ---: | ---: | ---: |
| Exact one-to-one | 42 | 16 | 9 |
| Consistent trio | 28 | 10 | 6 |
| Fuzzy counterparty | 7 | 10 | 6 |
| Fuzzy reference | 9 | 10 | 6 |
| Small date difference | 14 | 10 | 5 |
| Split payment | 0 | 8 | 6 |
| Batched payment | 0 | 8 | 6 |
| Multiple ledger entries | 0 | 6 | 4 |
| Partial payment | 0 | 0 | 6 |
| Similar counterparty | 0 | 0 | 5 |
| Identical amounts | 0 | 0 | 5 |
| Duplicate bank | 0 | 5 | 3 |
| Duplicate ledger | 0 | 5 | 3 |
| Missing bank | 0 | 4 | 2 |
| Missing ledger | 0 | 4 | 2 |
| Missing invoice | 0 | 4 | 2 |
| Amount discrepancy | 0 | 0 | 4 |
| Date discrepancy | 0 | 0 | 4 |
| Ambiguous | 0 | 0 | 6 |
| Unmatched | 0 | 0 | 4 |
| Conflicting evidence | 0 | 0 | 6 |

Easy is mostly exact and consistent trios, with a few fuzzy names, fuzzy references, and short date gaps. Medium adds split and batched payments, extra ledger lines, duplicates, and missing documents. Hard adds partial payments, lookalike names, repeated amounts, amount and date conflicts, ambiguity, unmatched rows, and contradictory evidence.

`--cover-scenarios` emits one of every type first, then fills any remaining draws from the difficulty weights. If the requested count is below 21, the cover still emits all 21 types. `configuration.scenario_count` is the request. `counts.scenarios` is how many cases were actually written.

## Sizes

Presets aim at about 100, 1,000, and 10,000 records in total. The generator converts that target into a scenario count using the average records per scenario for the selected difficulty, then reports the expanded total. Do not describe a preset as an exact record count.

The committed sample is `eval/datasets/v1`: generator 1.0.0, schema 1, seed 7, hard, small, development, cover on. It expanded to 25 scenarios and 100 records: 32 bank, 35 ledger, and 33 invoice. The total matching the "about 100" target is a result of that mix, not a padded file. The same small hard preset with seed 1 and cover off expanded to 105 records.

These counts and wall-clock times are one local run on Python 3.12.16. Each time includes building, writing, and validating. Seed 1, development split, cover off:

| Difficulty | Preset | Bank | Ledger | Invoice | Total | Scenarios | Seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy | Small | 33 | 33 | 33 | 99 | 33 | 0.0041 |
| Easy | Medium | 333 | 333 | 333 | 999 | 333 | 0.0240 |
| Easy | Large | 3333 | 3333 | 3333 | 9999 | 3333 | 0.2338 |
| Medium | Small | 31 | 36 | 28 | 95 | 28 | 0.0038 |
| Medium | Medium | 336 | 356 | 323 | 1015 | 279 | 0.0234 |
| Medium | Large | 3354 | 3635 | 3166 | 10155 | 2793 | 0.2266 |
| Hard | Small | 34 | 38 | 33 | 105 | 25 | 0.0067 |
| Hard | Medium | 346 | 344 | 337 | 1027 | 249 | 0.0228 |
| Hard | Large | 3197 | 3400 | 3460 | 10057 | 2494 | 0.2166 |

Only the small v1 sample is committed. Generate medium and large datasets when a run needs them.

The v1 sample, with cover on, contains 25 cases. Batched payment, missing ledger, multiple ledger entries, and split payment each appear twice. Every other type appears once.

## Integrity checks

`validate` rejects a dataset when any of these fail:

- Record ids are unique, opaque, and point at records that exist.
- Amounts are positive integers, currency is allowed, and direction is debit or credit.
- Dates parse, and bank account ids use the `SYN-` prefix.
- The raw-row hash matches the financial fields.
- Every input record appears in exactly one case.
- Exact, fuzzy, short-date, consistent, split, batched, multi-ledger, similar, and identical-amount groups balance across the three sources.
- Partial payments keep the outstanding remainder, and the cash records are fully allocated.
- Amount and date discrepancies match the labeled gap, and they are not given a settlement.
- Ambiguous cases have at least two equal invoices and do not identify one of them from the bank reference.
- Conflicting cases disagree on the invoice amount and do not choose a group.
- Missing-source cases do not contain the absent source and do not invent a settlement.
- A record's allocations never exceed its amount.
- Duplicate rows share a raw-row hash, are not allocated, and are counted once.
- Input files do not contain label tokens such as scenario names or `scn-` ids.
- Manifest hashes match the bytes on disk.

## Reproducibility

The same generator version, schema version, seed, difficulty, scenario count, cover flag, date window, and split produce byte-identical JSON on CPython 3.12. The seed is the first 8 bytes of a SHA-256 over those settings, passed to `random.Random`. Shuffling uses `randrange` rather than `random.shuffle`. Output JSON has sorted keys, two-space indentation, and a trailing newline. There is no generated-at timestamp.

Changing the seed or the split changes the records. Holdout uses the same code and a different split name in the seed material. Do not commit holdout output, and do not inspect it while tuning a future matcher.

New scenarios belong in the builder map and the weight tables. They do not require a new generator.

## Known limitations

- The committed v1 generator output stays USD so benchmark hashes remain stable. Application workspaces may use the eight supported native currencies. No fees, tax lines, reversals, conversion, or mixed-currency datasets.
- Descriptions are six fixed sentences. They do not vary by vendor.
- One synthetic bank account per dataset.
- Cross-case collisions of amount and counterparty are possible. The validator checks integrity inside a case.
- Duplicate rows are exact copies. The label does not decide which copy is the posting.
- This is not a bank-format parser and not an accuracy benchmark.
- The matching engine, grader, and baselines are not part of this package.
- Separating `labels/` from `inputs/` does not stop a process that can read the repository from reading the answers.
