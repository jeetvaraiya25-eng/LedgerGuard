# LedgerGuard evaluation report

Harness 1.0.0. Evaluation schema 1.

Adapter: abstain 1.0.0 (reference).
Dataset manifest SHA-256: 598212aba89d26d23b20c003426d2cb3600ef98558a9919de7fdbcbbe16d4a6c.
Seed 7. Configuration: `cover_scenarios=True, currency=USD, date_window_days=5, difficulty=hard, preset=small, scenario_count=25, sign_convention=cash-v1, split=development`.

No single aggregate score is reported. Read accuracy, coverage, and safety together.

## Accuracy

| Metric | Numerator | Denominator | Value |
| --- | ---: | ---: | ---: |
| allocation_precision | 0 | 0 | n/a |
| allocation_recall | 0 | 79 | 0.000000 |
| allocation_f1 | 0 | 79 | 0.000000 |
| record_link_precision | 0 | 0 | n/a |
| record_link_recall | 0 | 117 | 0.000000 |
| record_link_f1 | 0 | 117 | 0.000000 |
| exact_group_accuracy | 3 | 25 | 0.120000 |
| scenario_accuracy | 0 | 25 | 0.000000 |
| record_correctness | 29 | 100 | 0.290000 |
| disposition_accuracy | 2 | 25 | 0.080000 |
| exception_classification_accuracy | 0 | 11 | 0.000000 |
| review_requirement_accuracy | 10 | 25 | 0.400000 |
| partial_settlement_accuracy | 0 | 1 | 0.000000 |
| outstanding_balance_accuracy | 0 | 1 | 0.000000 |
| discrepancy_detection_accuracy | 0 | 2 | 0.000000 |
| repeated_allocations | 0 |  |  |
| repeated_record_claims | 0 |  |  |

## Safety

| Metric | Numerator | Denominator | Value |
| --- | ---: | ---: | ---: |
| wrongful_auto_resolution_of_auto | 0 | 0 | n/a |
| wrongful_auto_resolution_of_all | 0 | 25 | 0.000000 |
| correct_auto_resolution_of_auto | 0 | 0 | n/a |
| correct_auto_resolution_of_all | 0 | 25 | 0.000000 |
| auto_resolution_coverage | 0 | 25 | 0.000000 |
| missed_exception_rate | 0 | 11 | 0.000000 |
| unnecessary_escalation_rate | 15 | 15 | 1.000000 |
| correct_escalation_rate | 10 | 10 | 1.000000 |
| ambiguity_handling_accuracy | 0 | 1 | 0.000000 |
| duplicate_handling_accuracy | 0 | 2 | 0.000000 |
| unsupported_match_rate | 0 | 25 | 0.000000 |
| unaccounted_record_rate | 0 | 100 | 0.000000 |

## Integrity violations

Count: 0.


## Scenario breakdown

| Scenario | Evaluated | Correct | Incorrect | Unresolved | False matches | Missed matches | Wrongful auto | Integrity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| exact_one_to_one | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| fuzzy_counterparty | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| fuzzy_reference | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| small_date_difference | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| consistent_trio | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| split_payment | 2 | 0 | 2 | 0 | 0 | 2 | 0 | 0 |
| batched_payment | 2 | 0 | 2 | 0 | 0 | 2 | 0 | 0 |
| multiple_ledger_entries | 2 | 0 | 2 | 0 | 0 | 2 | 0 | 0 |
| partial_payment | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| similar_counterparty | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| identical_amounts | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| duplicate_bank | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| duplicate_ledger | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| missing_bank | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| missing_ledger | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| missing_invoice | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| amount_discrepancy | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| date_discrepancy | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| ambiguous | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| unmatched | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| conflicting_evidence | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

## Performance

Total duration status: measured. Value (ms): 0.07145799463614821.
Throughput status: measured. Value: 1399423.54258866.
Latency status: unavailable. Mean: None. Median: None. P95: None. P99: None.
Model: unavailable. Calls: None. Cost: None.
Recovery: unavailable.

## Limitations

- No composite score is produced. Safety, coverage, and accuracy are reported separately.
- An always-escalate run can show no wrongful auto-resolutions while scenario accuracy and coverage stay low.
- Natural-language explanation quality is not evaluated. There is no language-model judge.
- Process separation and directory separation are not access-control boundaries against untrusted code.
- Fault-recovery rate is unavailable until a resilience system exists.
- The exact-match reference baseline is not the production matching engine.
- An oracle fixture reads ground truth and is not a reconciliation benchmark.
