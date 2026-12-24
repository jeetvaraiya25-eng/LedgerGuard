/**
 * The landing page's benchmark section: the 25 synthetic v1 cases, scored by the exact-match
 * reference and by LedgerGuard's deterministic matcher, and the recorded allocation figures.
 *
 * The exact-match column is eval/baselines/v1-exact/results.json. The deterministic column is
 * the recorded run in docs/matching.md (22/25; partial payment, amount discrepancy and unmatched
 * scored as misses, each escalated with no automatic settlement). benchmarks.test.ts checks both.
 * Development split only. Not a bank result and not a live AI result.
 */

export type BenchCase = {
  /** The harness scenario type. */
  type: string
  label: string
  /** Scored correct by the exact-match reference. */
  exact: boolean
  /** Scored correct by the deterministic matcher. */
  rules: boolean
}

/** In the harness's scenario order; a type with two cases appears twice. */
export const benchCases: BenchCase[] = [
  { type: "exact_one_to_one", label: "Exact one-to-one", exact: true, rules: true },
  { type: "fuzzy_counterparty", label: "Fuzzy counterparty", exact: false, rules: true },
  { type: "fuzzy_reference", label: "Fuzzy reference", exact: false, rules: true },
  { type: "small_date_difference", label: "Small date difference", exact: false, rules: true },
  { type: "consistent_trio", label: "Consistent trio", exact: true, rules: true },
  { type: "split_payment", label: "Split payment", exact: false, rules: true },
  { type: "split_payment", label: "Split payment", exact: false, rules: true },
  { type: "batched_payment", label: "Batched payment", exact: false, rules: true },
  { type: "batched_payment", label: "Batched payment", exact: false, rules: true },
  { type: "multiple_ledger_entries", label: "Multiple ledger entries", exact: false, rules: true },
  { type: "multiple_ledger_entries", label: "Multiple ledger entries", exact: false, rules: true },
  { type: "partial_payment", label: "Partial payment", exact: false, rules: false },
  { type: "similar_counterparty", label: "Similar counterparty", exact: true, rules: true },
  { type: "identical_amounts", label: "Identical amounts", exact: true, rules: true },
  { type: "duplicate_bank", label: "Duplicate bank row", exact: false, rules: true },
  { type: "duplicate_ledger", label: "Duplicate ledger row", exact: false, rules: true },
  { type: "missing_bank", label: "Missing bank row", exact: false, rules: true },
  { type: "missing_ledger", label: "Missing ledger row", exact: false, rules: true },
  { type: "missing_ledger", label: "Missing ledger row", exact: false, rules: true },
  { type: "missing_invoice", label: "Missing invoice", exact: false, rules: true },
  { type: "amount_discrepancy", label: "Amount discrepancy", exact: false, rules: false },
  { type: "date_discrepancy", label: "Date discrepancy", exact: false, rules: true },
  { type: "ambiguous", label: "Ambiguous", exact: false, rules: true },
  { type: "unmatched", label: "Unmatched", exact: false, rules: false },
  { type: "conflicting_evidence", label: "Conflicting evidence", exact: false, rules: true },
]

export type Mode = "exact" | "rules"

export const modes: { id: Mode; name: string; score: string; correct: number; note: string }[] = [
  {
    id: "exact",
    name: "Exact-match reference",
    score: "4/25",
    correct: 4,
    note: "Links a bank row, ledger row and invoice only when amount, currency, date, counterparty, reference and direction all agree.",
  },
  {
    id: "rules",
    name: "LedgerGuard rules",
    score: "22/25",
    correct: 22,
    note: "The rules also check for duplicates, spelling differences and split payments.",
  },
]

/** The three cases the deterministic run scored as misses, and what it did with each. */
export const misses: { type: string; label: string; outcome: string }[] = [
  { type: "partial_payment", label: "Partial payment", outcome: "The payment was short. The rules left the invoice open for review." },
  { type: "amount_discrepancy", label: "Amount discrepancy", outcome: "The payment was short. The rules left the invoice open for review." },
  { type: "unmatched", label: "Unmatched", outcome: "Escalated as unresolved, not labelled unmatched. Nothing settled." },
]

export const figures = [
  { label: "Allocation precision", value: "100%", ratio: "76/76" },
  { label: "Allocation recall", value: "96.20%", ratio: "76/79" },
  { label: "Allocation F1", value: "98.06%", ratio: "152/155" },
  { label: "Wrongful auto-resolutions", value: "0", ratio: "0/25" },
  { label: "Unaccounted records", value: "0", ratio: "0/100" },
]

export const benchSource = "Recorded run · synthetic v1 development sample, 100 records, 25 cases · not a bank result"

export type Box = [number, number, number, number]

/** Written by scripts/sculptures/render_sculptures.py (blades-anchors.json). */
export const bladesAnchors = {
  blades: [
    [0.08003, 0.04196, 0.11303, 0.55414],
    [0.11365, 0.05348, 0.14665, 0.56566],
    [0.14727, 0.06499, 0.18028, 0.57717],
    [0.18089, 0.07651, 0.2139, 0.58869],
    [0.21452, 0.08803, 0.24752, 0.60021],
    [0.24814, 0.09955, 0.28114, 0.61173],
    [0.28176, 0.11106, 0.31477, 0.62324],
    [0.31538, 0.12258, 0.34839, 0.63476],
    [0.34901, 0.1341, 0.38201, 0.64628],
    [0.38263, 0.14562, 0.41563, 0.6578],
    [0.41625, 0.15713, 0.44926, 0.66932],
    [0.44988, 0.16865, 0.48288, 0.68083],
    [0.4835, 0.18017, 0.5165, 0.69235],
    [0.51712, 0.19169, 0.55012, 0.70387],
    [0.55074, 0.2032, 0.58375, 0.71539],
    [0.58437, 0.21472, 0.61737, 0.7269],
    [0.61799, 0.22624, 0.65099, 0.73842],
    [0.65161, 0.23776, 0.68462, 0.74994],
    [0.68523, 0.24928, 0.71824, 0.76146],
    [0.71886, 0.26079, 0.75186, 0.77297],
    [0.75248, 0.27231, 0.78548, 0.78449],
    [0.7861, 0.28383, 0.81911, 0.79601],
    [0.81972, 0.29535, 0.85273, 0.80753],
    [0.85335, 0.30686, 0.88635, 0.81905],
    [0.88697, 0.31838, 0.91997, 0.83056],
  ],
  deck: [0.48021, 0.71243],
} as { blades: Box[]; deck: [number, number] }

export const BLADES_ASPECT = 2.6
