# Human review

A run can finish as `COMPLETED_WITH_REVIEW` while some records stay unresolved. Those records are not marked reconciled. `COMPLETED` means every source record in the dataset is accounted for by an authorized allocation or an explicit non-match decision that the gate accepted.

## When a review is opened

The worker persists the existing matcher and agent result, then runs `gate_deterministic` again. Only a decision that is `auto_resolved` after that second gate gets `financial_allocations` with `authorization_source` `automatic`. An investigator proposal is stored as an investigation. It is not an allocation.

Every other decision opens a `review_requests` row with status `OPEN`. The reasons include ambiguous matches, amount or date discrepancies, duplicate records, missing bank evidence, missing ledger evidence, missing invoice evidence, a missing counterpart, an unsupported partial, an overpayment, conflicting evidence, and a provider failure that a person still has to judge. Missing evidence is not described as a confirmed financial loss. The row stores the source record ids, the proposed allocation when one exists, competing candidates, amounts, the verifier verdict, and the integrity verdict.

## Reviewer actions

A human approval cannot join records from different currencies. The integrity gate rejects that proposal even if a reviewer or a model requests it. `POST /reviews/{review_id}/decision` accepts `approve`, `reject`, `needs_investigation`, or `unresolved`. The action must be sent explicitly. The screen does not preselect Reject. The caller must be the workspace owner. The reviewer id is the token subject. The comment must contain at least 12 characters after trimming.

`reject`, `needs_investigation`, and `unresolved` record the comment and close the review. They do not create an allocation. The stored comment is returned on the decided review to the workspace owner and is not editable. A second decision is rejected. The comment is not rewritten.

On the production review screen, superseded review `12069b3e-4ac5-41e0-9c6c-d90bb6f2ea12` shows the stored comment "Supported partial approval of 4000 cents on invoice r2-pp-invoice." and decided time 25 Dec 2026, 06:20:29 UTC. The review is superseded and has no decision form.

`approve` reloads the source rows and the allocations already committed, recomputes the cents, and calls `review_proposal`. Hard failures are rejected with `integrity_rejected`. They include a fabricated or unknown record, over-allocation, a duplicate or blocked record, the wrong currency, an incompatible direction, unbalanced totals, a cash total that is not fully allocated, a missing source, an empty allocation, and competing partials. A person cannot approve those.

Soft evidence failures can be approved when the comment is present. Those codes are `partial_not_linked`, `partial_without_explicit_evidence`, `reference_or_party`, `date_window`, and `verifier_required`. The stored decision has `human_authorized` true, `auto_resolved` false, and `authorization_source` `human`. The explanation is fixed: "Authorized by a human reviewer. This is an internal reconciliation decision, not a payment or an AI verification."

The demonstration shortfall can be approved as 4000, 4000, and 4000 cents across the bank, ledger, and invoice. The invoice may be partial. The cash rows must be fully allocated, and the three allocated totals must be equal. Approval must send the invoice record id, not a bank or ledger candidate id. A case with more than one invoice, or with no invoice, cannot be approved from the review form.

A soft partial approval can be stored with integrity verdict `INSUFFICIENT_EVIDENCE`. That is not an integrity `PASS`. The human authorization is a separate record. Production approval of the Phase 2 partial used that path: 4000 cents were allocated to invoice `r2-pp-invoice`, outstanding became 6000 cents, and the stored integrity verdict remained `INSUFFICIENT_EVIDENCE`.

## Current and superseded reviews

Only a review on the latest `COMPLETED` or `COMPLETED_WITH_REVIEW` run of its dataset can be decided. That is the same latest-completed-run rule used for workspace financial balances. A later queued, processing, failed, or cancelled run does not supersede the current run.

When a later run completes, earlier reviews stay `OPEN` or keep the decision they already have. They are not silently approved or rejected. The review queue defaults to current actionable reviews. The Superseded filter lists earlier reviews for inspection. Those reviews are read-only and explain that a later completed run is now current.

`POST /reviews/{review_id}/decision` rejects a superseded review with 409 and `conflict`. The message is "This review belongs to a superseded reconciliation run and is read-only."

A later run re-reads the immutable source rows and writes a new set of decisions. It does not copy a previous human authorization onto the new run. The earlier human decision remains on the historical run. Legitimate reruns are allowed.

If a dataset already has human-authorized decisions, `GET /datasets/{dataset_id}/run-notice` reports that confirmation is required. `POST /datasets/{dataset_id}/runs` then requires `confirm_fresh_reconciliation` true. The notice states that the new run is a fresh reconciliation, previous human decisions remain preserved, previous authorizations are not carried forward, unresolved cases may require human review again, and the latest completed run becomes the current financial snapshot. The backend re-checks this under the dataset lock, so a stale screen or a concurrent approval cannot skip the confirmation.

## Concurrency

The review row and the run row are locked with `SELECT FOR UPDATE` before the decision is written. The dataset row is then locked, and the latest completed run is read again. Completing a run also locks that dataset row. A review cannot be authorized after its run has been superseded. A second decision on a review that is no longer `OPEN` returns 409. Two approvals of the same open review serialize on that lock. One commits and the other receives 409. The allocation trigger still rejects an over-allocation if a concurrent decision races past the application check.

A human approval is not stored as a verifier verdict. The integrity gate still rejects a proposal whose records do not share one currency. A reviewer cannot override that check.
