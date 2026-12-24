/**
 * Figures shown in the landing hero dashboard.
 *
 * Nothing here is live workspace data. Every value comes from a committed source and is
 * checked by hero-data.test.ts:
 * - `v1Sample` and `sampleTrios`: the synthetic dataset in eval/datasets/v1/inputs.
 * - `recordedRun`: the deterministic matcher run recorded in docs/matching.md.
 */

export const v1Sample = {
  bankRows: 32,
  ledgerLines: 35,
  invoices: 33,
  /** Sum of amount_cents over all 33 synthetic invoices, both directions (gross). */
  invoiceGrossCents: 5_176_500,
  firstBookedOn: "2026-01-09",
  lastBookedOn: "2026-06-03",
} as const

export const recordedRun = {
  adapter: "Deterministic matcher",
  autoResolved: 16,
  escalated: 14,
  scenarioAccuracy: { correct: 22, total: 25 },
  allocationPrecision: { correct: 76, total: 76 },
  allocationRecall: { correct: 76, total: 79 },
} as const

export type SampleSource = "bank" | "ledger" | "invoices"

/** Two references that appear in all three synthetic sources. Amounts are integer cents. */
export const sampleTrios = [
  {
    reference: "INV-56792",
    counterparty: "Westmere Tinware",
    bookedOn: "2026-05-03",
    amounts: { bank: 158_800, ledger: 158_800, invoices: 158_800 },
  },
  {
    reference: "INV-64208",
    counterparty: "Cinder Route Logistics",
    bookedOn: "2026-03-13",
    amounts: { bank: 23_300, ledger: 23_300, invoices: 201_400 },
  },
] as const
