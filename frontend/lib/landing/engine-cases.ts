/**
 * The three synthetic v1 cases replayed by the landing page's reconciliation engine section.
 *
 * Every record is a real row in eval/datasets/v1/inputs. Each outcome is the decision the
 * deterministic matcher (backend/app/matching) returns for those rows: one exact trio it
 * authorizes, and two cases it escalates for review without allocating anything.
 * engine-cases.test.ts checks the rows, the dataset labels and the documented rules.
 */

import type { SampleSource } from "./hero-data"

export type EngineRecord = {
  source: SampleSource
  reference: string
  counterparty: string
  amountCents: number
  bookedOn: string
}

export type EngineCase = {
  id: "exact" | "shortfall" | "ambiguous"
  /** Short tab label. */
  label: string
  /** The rule id the matcher reports for this case. */
  rule: "exact_trio" | "partial_or_amount_discrepancy" | "ambiguous"
  /** The scenario type in eval/datasets/v1/labels/labels.json. */
  scenarioType: "exact_one_to_one" | "partial_payment" | "ambiguous"
  outcome: "authorized" | "review"
  records: EngineRecord[]
  /** What leaves the engine. */
  result: { reference: string; counterparty: string; note: string }
  /** One sentence for the readout and for screen readers. */
  summary: string
}

export const engineCases: EngineCase[] = [
  {
    id: "exact",
    label: "Exact match",
    rule: "exact_trio",
    scenarioType: "exact_one_to_one",
    outcome: "authorized",
    records: [
      { source: "bank", reference: "INV-95724", counterparty: "Mossglen Nurseries", amountCents: 6_800, bookedOn: "2026-01-14" },
      { source: "ledger", reference: "INV-95724", counterparty: "Mossglen Nurseries", amountCents: 6_800, bookedOn: "2026-01-14" },
      { source: "invoices", reference: "INV-95724", counterparty: "Mossglen Nurseries", amountCents: 6_800, bookedOn: "2026-01-14" },
    ],
    result: { reference: "INV-95724", counterparty: "Mossglen Nurseries", note: "Matched" },
    summary:
      "Bank, ledger and invoice all show INV-95724 for $68.00 on the same day. The exact-trio rule authorizes the match automatically.",
  },
  {
    id: "shortfall",
    label: "Shortfall",
    rule: "partial_or_amount_discrepancy",
    scenarioType: "partial_payment",
    outcome: "review",
    records: [
      { source: "bank", reference: "INV-64208", counterparty: "Cinder Route Logistics", amountCents: 23_300, bookedOn: "2026-03-13" },
      { source: "ledger", reference: "INV-64208", counterparty: "Cinder Route Logistics", amountCents: 23_300, bookedOn: "2026-03-13" },
      { source: "invoices", reference: "INV-64208", counterparty: "Cinder Route Logistics", amountCents: 201_400, bookedOn: "2026-03-13" },
    ],
    result: { reference: "INV-64208", counterparty: "Cinder Route Logistics", note: "Nothing allocated" },
    summary:
      "Cash of $233.00 meets an invoice of $2,014.00. It could be a partial payment or an amount discrepancy, so the engine allocates nothing and sends the case to review.",
  },
  {
    id: "ambiguous",
    label: "Ambiguous",
    rule: "ambiguous",
    scenarioType: "ambiguous",
    outcome: "review",
    records: [
      { source: "bank", reference: "PAY-68179", counterparty: "Pellham Dry Goods", amountCents: 287_200, bookedOn: "2026-02-16" },
      { source: "ledger", reference: "PAY-68179", counterparty: "Pellham Dry Goods", amountCents: 287_200, bookedOn: "2026-02-16" },
      { source: "invoices", reference: "INV-78070", counterparty: "Pellham Dry Goods", amountCents: 287_200, bookedOn: "2026-02-16" },
      { source: "invoices", reference: "INV-43896", counterparty: "Pellham Dry Goods", amountCents: 287_200, bookedOn: "2026-02-16" },
    ],
    result: { reference: "PAY-68179", counterparty: "Pellham Dry Goods", note: "No invoice chosen" },
    summary:
      "A $2,872.00 payment fits two equal invoices, INV-78070 and INV-43896, and its reference matches neither. The engine chooses no invoice and sends the case to review.",
  },
]

/** Cash minus invoice for the shortfall case, in cents. */
export const shortfallGapCents = 201_400 - 23_300
