# Financial reporting metrics

These amounts are integer minor units. For the eight supported currencies, one major unit is 100 minor units. The database and API field names still say cents. They describe a reconciliation decision. They do not move money and they do not authorize a settlement.

Bank, ledger, and invoice rows that describe one settlement are counted once. Their amounts are not added together.

## Outstanding amount

`outstanding_cents` is the confirmed unpaid remainder of an invoice after an authorized allocation: invoice cents minus that invoice's authorized allocation.

Outstanding is confirmed only after an automatic or human authorization. An unresolved case does not invent an outstanding balance. The stored value stays 0, and the API sets `outstanding_known` to false so a screen can show **Not confirmed** instead of a confirmed zero.

A later human approval of an explicit partial settlement can confirm outstanding. That approval still has to pass the integrity gate.

## Discrepancy amount

`discrepancy_cents` is a measured absolute amount gap.

- Conflicting evidence stores the absolute gap between the two invoice amounts.
- An unresolved cash shortfall stores the observed settlement shortfall.
- An unresolved overpayment stores the observed overage.
- Missing source evidence does not store a discrepancy, because the present rows agree.

A positive discrepancy does not classify an unresolved shortfall as a confirmed amount discrepancy rather than a partial payment. The matcher still keeps both hypotheses and allocates nothing.

## Observed settlement shortfall

`observed_shortfall_cents` is invoice cents minus cash cents when the cash rows and invoice rows can be counted once, the cash totals agree, the currency is the same, and the directions follow cash-v1.

The Phase 1 gap case is a $100.00 invoice and $40.00 bank and ledger rows. The observed shortfall is 6000 cents. Nothing is authorized.

If the rows cannot be counted once, the shortfall is unknown. It is not written as a confirmed zero.

## Authorized allocation

`authorized_allocation_cents` is the invoice cents committed by the integrity gate or by a human reviewer, counted once from the stored allocations. Bank and ledger rows that describe the same settlement are not added again. Escalated cases have none. A human partial authorization counts the approved invoice cents, not the full invoice amount. The overview labels this total **Authorized settlement**. Automatic and human allocations on the current completed run of each dataset are included. A later fresh run does not keep the previous human authorization in the current total.

The four Phase 1 automatic settlements authorize 5000 + 7500 + 9000 + 6000 = 27500 cents.

## Unresolved financial exposure

`unresolved_exposure_cents` is the amount of a case that has no authorized settlement, counted once.

- Missing bank, ledger, or invoice evidence uses the agreed amount of the two present rows. That amount is missing evidence, not a confirmed loss.
- A duplicate pair uses the amount counted once. Two $33.00 copies are 3300 cents, not 6600.
- An ambiguous case uses the cash amount once. Two $30.00 invoice candidates are not added to 6000.
- An unresolved shortfall uses the invoice amount, because that invoice has no authorized allocation.
- An authorized full settlement has exposure 0. An authorized partial has exposure equal to the confirmed outstanding remainder.
- A single leftover record has unknown exposure. The row amount is not treated as a confirmed total.

Unresolved exposure is not added to outstanding or discrepancy.

## Unknown amounts

When the source rows are insufficient, the reporting layer returns null and a known flag of false. It does not invent a financial amount.

## Aggregation

Current workspace balances use the latest `COMPLETED` or `COMPLETED_WITH_REVIEW` run of each dataset. A later failed, cancelled, queued, or processing run does not replace that completed run.

Repeating reconciliation of the same dataset does not add a second copy of that dataset's outstanding, discrepancy, unresolved exposure, authorized allocation, unmatched records, automatic authorizations, or current pending reviews. Historical runs remain readable. Current pending reviews are the open reviews on those latest completed runs, and the review queue uses the same set.

Independent datasets are added. The same `record_id` in two datasets is two source rows. Those rows are not silently treated as one transaction.

Workspace outstanding is the sum of confirmed `outstanding_cents` on current-run decisions. Workspace discrepancy is the sum of stored `discrepancy_cents` on those decisions. Workspace unresolved exposure is the sum of known exposure amounts. These three totals stay separate.

`outstanding_known` is false when any current decision has unconfirmed outstanding, or when a dataset with records has no completed run. Confirmed outstanding of zero does not mean every obligation is settled.

`observed_shortfall_cents` is the sum of observed differences derived from current-run source rows. It can differ from stored discrepancy on a historical run. Unknown observed differences are excluded from that sum and counted in `observed_shortfall_unknown`.

Unknown unresolved exposure is excluded from the exposure total and counted in `unresolved_exposure_unknown`. Unresolved exposure is not a confirmed financial loss.

`run_count`, `record_count`, model usage, recovery events, and audit history stay workspace-wide processing statistics.

Amounts in different currencies are not added into one total. `amount_cents` and the related integer fields are minor units of the workspace currency. If current completed runs mix currencies, or the currency does not match the workspace, `amounts_available` is false and the money totals are null. Existing USD workspaces keep the same integer results.

## Historical runs

A correction does not rewrite stored decisions, review requests, audit events, or execution events from an earlier run. Those rows keep the amounts and events that were stored at the time.

A new run after this correction stores the observed shortfall and the specific missing-source reason. Read APIs can also compute observed shortfall, missing evidence, and unresolved exposure from the stored source rows without changing the earlier stored discrepancy. Screens that show the stored discrepancy column continue to show the historical stored value. When the derived observed difference differs from that stored value, the screen also shows the observed difference.
