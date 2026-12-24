/**
 * The landing page's financial integrity section: the checks the deterministic gate runs
 * (backend/app/integrity) and four cases replayed through them.
 *
 * Every row is a real record in eval/datasets/v1/inputs. The rule settlement is the
 * matcher's recorded decision. The other three are illustrative proposals; the verdict
 * each one shows is what integrity-v1 returns for those rows, reproduced by
 * scripts/integrity/check_landing_cases.py. integrity.test.ts checks the rows against the
 * dataset and the failure codes against the backend source.
 */

export type CheckId = "source" | "currency" | "balance" | "direction" | "allocation" | "evidence"

export type Check = {
  id: CheckId
  index: string
  name: string
  /** One line, shown under the name. */
  method: string
  /** The backend failure codes this check stands for. */
  codes: string[]
}

export const checks: Check[] = [
  {
    id: "source",
    index: "01",
    name: "Source rows",
    method: "Re-read from the input. Edited, duplicated or already settled rows are blocked.",
    codes: ["unknown_record", "blocked_record"],
  },
  {
    id: "currency",
    index: "02",
    name: "One currency",
    method: "Every row in the proposal shares a currency.",
    codes: ["currency"],
  },
  {
    id: "balance",
    index: "03",
    name: "Cents balance",
    method: "Bank, ledger and invoice totals agree, in integer cents.",
    codes: ["unbalanced_sources", "cash_totals"],
  },
  {
    id: "direction",
    index: "04",
    name: "Direction",
    method: "Bank and ledger entries run the right way for the invoice.",
    codes: ["direction"],
  },
  {
    id: "allocation",
    index: "05",
    name: "Allocation",
    method: "No row listed twice or used beyond its amount.",
    codes: ["repeated_allocation", "over_allocation", "non_positive_allocation"],
  },
  {
    id: "evidence",
    index: "06",
    name: "Evidence",
    method: "Reference, counterparty and dates. A shortfall needs explicit partial-payment wording.",
    codes: ["reference_or_party", "partial_without_explicit_evidence", "date_window", "competing_candidate"],
  },
]

export type Row = { source: "Bank statement" | "Ledger" | "Invoice"; reference: string; amountCents: number }

export type IntegrityCase = {
  id: "rule" | "proposal" | "twice" | "ambiguous"
  /** Tab label. */
  label: string
  /** The record riding the arc. */
  chip: string
  /** Who proposed it. */
  proposer: string
  /** Shown under the readout. */
  source: string
  /** The rows the gate recomputes. */
  rows: Row[]
  /** The check that stops it, or null when every check passes. */
  failAt: CheckId | null
  /** The backend failure code integrity-v1 returns for these rows. */
  code: string | null
  /** The backend verdict for these rows. */
  verdict: "PASS" | "FAIL" | "CONFLICTING_EVIDENCE" | "INSUFFICIENT_EVIDENCE"
  outcome: "authorized" | "review"
  /** The readout when the gate decides. */
  result: { title: string; text: string }
}

const RECORDED = "Synthetic v1 records. Recorded deterministic result."
const ILLUSTRATIVE = "Illustrative proposal on synthetic v1 records. The verdict is what integrity-v1 returns for them."

export const integrityCases: IntegrityCase[] = [
  {
    id: "rule",
    label: "Rule settlement",
    chip: "INV-95724 · $68.00",
    proposer: "Matcher, exact trio",
    source: RECORDED,
    rows: [
      { source: "Bank statement", reference: "INV-95724", amountCents: 6_800 },
      { source: "Ledger", reference: "INV-95724", amountCents: 6_800 },
      { source: "Invoice", reference: "INV-95724", amountCents: 6_800 },
    ],
    failAt: null,
    code: null,
    verdict: "PASS",
    outcome: "authorized",
    result: {
      title: "Authorized",
      text: "Every check passes, so the settlement is authorized. Rule settlements go through the same gate as AI proposals.",
    },
  },
  {
    id: "proposal",
    label: "AI proposal",
    chip: "INV-64208 · settle in full",
    proposer: "AI investigator. Verifier: SUPPORTED",
    source: ILLUSTRATIVE,
    rows: [
      { source: "Bank statement", reference: "INV-64208", amountCents: 23_300 },
      { source: "Ledger", reference: "INV-64208", amountCents: 23_300 },
      { source: "Invoice", reference: "INV-64208", amountCents: 201_400 },
    ],
    failAt: "balance",
    code: "unbalanced_sources",
    verdict: "FAIL",
    outcome: "review",
    result: {
      title: "Rejected. Held for human review",
      text: "$233.00 of cash cannot settle a $2,014.00 invoice. The verifier agreed with the proposal; agreement is not proof.",
    },
  },
  {
    id: "twice",
    label: "Counted twice",
    chip: "INV-95724 · again",
    proposer: "A second proposal for rows already settled",
    source: ILLUSTRATIVE,
    rows: [
      { source: "Bank statement", reference: "INV-95724", amountCents: 6_800 },
      { source: "Ledger", reference: "INV-95724", amountCents: 6_800 },
      { source: "Invoice", reference: "INV-95724", amountCents: 6_800 },
    ],
    failAt: "source",
    code: "blocked_record",
    verdict: "CONFLICTING_EVIDENCE",
    outcome: "review",
    result: {
      title: "Rejected. Held for human review",
      text: "These rows already settled INV-95724. A row is counted once, so the same $68.00 cannot settle anything again.",
    },
  },
  {
    id: "ambiguous",
    label: "Ambiguous",
    chip: "PAY-68179 → INV-78070",
    proposer: "AI investigator. Verifier: SUPPORTED",
    source: ILLUSTRATIVE,
    rows: [
      { source: "Bank statement", reference: "PAY-68179", amountCents: 287_200 },
      { source: "Ledger", reference: "PAY-68179", amountCents: 287_200 },
      { source: "Invoice", reference: "INV-78070", amountCents: 287_200 },
    ],
    failAt: "evidence",
    code: "reference_or_party",
    verdict: "INSUFFICIENT_EVIDENCE",
    outcome: "review",
    result: {
      title: "Needs review",
      text: "The cents balance, but the payment reference matches neither of two equal invoices. The gate will not pick one.",
    },
  },
]

type Point = [number, number]

/**
 * Where the column's parts fall in public/landing/sculpture-column.webp, as fractions of its
 * width and height: for each block, top first (check 01), its front and right-side faces and the
 * record's stop on the rails; the gantry where records enter; the sill where an authorized
 * record leaves; and two rail points a record's width apart. Written by the render script to
 * scripts/sculptures/column-anchors.json; integrity.test.ts checks this copy against it.
 */
export const columnAnchors = {
  blocks: [
    {
      front: [
        [0.30311, 0.24217],
        [0.60975, 0.24027],
        [0.60857, 0.33255],
        [0.30508, 0.32861],
      ] as Point[],
      side: [
        [0.62167, 0.24035],
        [0.6912, 0.24335],
        [0.68937, 0.32617],
        [0.62037, 0.33239],
      ] as Point[],
      stop: [0.43977, 0.28634] as Point,
    },
    {
      front: [
        [0.3053, 0.33842],
        [0.60844, 0.343],
        [0.6073, 0.43311],
        [0.30722, 0.42295],
      ] as Point[],
      side: [
        [0.62023, 0.34282],
        [0.68916, 0.33557],
        [0.68737, 0.41664],
        [0.61896, 0.4327],
      ] as Point[],
      stop: [0.44047, 0.38604] as Point,
    },
    {
      front: [
        [0.30744, 0.43254],
        [0.60717, 0.44332],
        [0.60605, 0.53134],
        [0.30932, 0.51524],
      ] as Point[],
      side: [
        [0.61882, 0.44289],
        [0.68716, 0.42584],
        [0.68541, 0.50522],
        [0.61759, 0.53068],
      ] as Point[],
      stop: [0.44115, 0.48345] as Point,
    },
    {
      front: [
        [0.30954, 0.52462],
        [0.60593, 0.54131],
        [0.60483, 0.62731],
        [0.31138, 0.60554],
      ] as Point[],
      side: [
        [0.61745, 0.54064],
        [0.68521, 0.51423],
        [0.68349, 0.59196],
        [0.61624, 0.62643],
      ] as Point[],
      stop: [0.44181, 0.57866] as Point,
    },
    {
      front: [
        [0.31159, 0.61472],
        [0.60471, 0.63706],
        [0.60364, 0.7211],
        [0.31339, 0.69391],
      ] as Point[],
      side: [
        [0.6161, 0.63615],
        [0.68329, 0.60079],
        [0.68161, 0.67693],
        [0.61492, 0.72],
      ] as Point[],
      stop: [0.44247, 0.67174] as Point,
    },
    {
      front: [
        [0.3136, 0.70289],
        [0.60352, 0.73063],
        [0.60248, 0.81279],
        [0.31536, 0.78041],
      ] as Point[],
      side: [
        [0.61479, 0.72951],
        [0.68142, 0.68558],
        [0.67977, 0.76018],
        [0.61364, 0.81148],
      ] as Point[],
      stop: [0.4431, 0.76275] as Point,
    },
  ],
  entry: [0.43893, 0.16707] as Point,
  exit: [0.44342, 0.80857] as Point,
  recordLeft: [0.33874, 0.28598] as Point,
  recordRight: [0.54539, 0.28671] as Point,
}

/** Width over height of the column renders. */
export const COLUMN_ASPECT = 0.72

/**
 * What the moving record shows: who proposed it, and the invoice it would settle with that
 * invoice's amount. Taken from the case's own rows, so it cannot drift from them.
 */
export function recordOf(c: IntegrityCase): { kind: string; reference: string; amountCents: number } {
  const invoice = c.rows.find((r) => r.source === "Invoice") ?? c.rows[c.rows.length - 1]
  return {
    kind: c.id === "rule" ? "Matcher" : "AI proposal",
    reference: invoice.reference,
    amountCents: invoice.amountCents,
  }
}
