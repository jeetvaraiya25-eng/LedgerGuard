/**
 * Content for the landing workflow section.
 *
 * Every stage description is checked against the backend by workflow.test.ts: the matcher's
 * stage order, its limits, the row hash, the verifier rule and the integrity gate. The fast route
 * replays synthetic v1 record INV-95724, which the deterministic matcher authorizes with the
 * exact-trio rule. The AI route is illustrative: it shows where the agents sit, not a recorded
 * model result.
 */

export type Point = readonly [number, number]

/**
 * Where the rendered sculpture's parts fall in public/landing/sculpture-rail.webp, as fractions
 * of the image (0-1 across, 0-1 down). Written by scripts/sculptures/render_sculptures.py into
 * scripts/sculptures/rail-anchors.json.
 */
export const railAnchors = {
  rail: 0.63739,
  railEnd: 0.85,
  gate: [0.8119, 0.63739] as Point,
  gateTop: [0.8119, 0.45425] as Point,
  gateBase: [0.8119, 0.80644] as Point,
  stations: [0.11429, 0.21905, 0.32381, 0.42857, 0.53333],
  stationTop: 0.53596,
  stationBase: 0.73318,
  investigator: [0.63048, 0.37461] as Point,
  verifier: [0.71238, 0.37461] as Point,
  /** The arch, from where it leaves the rail to where it lands, in 41 even steps. */
  arch: [
    [0.56905, 0.63739],
    [0.57417, 0.63492],
    [0.57929, 0.62756],
    [0.5844, 0.61551],
    [0.58952, 0.59905],
    [0.59464, 0.57859],
    [0.59976, 0.55464],
    [0.60488, 0.52778],
    [0.61, 0.49868],
    [0.61512, 0.46805],
    [0.62024, 0.43664],
    [0.62536, 0.40524],
    [0.63048, 0.37461],
    [0.6356, 0.3455],
    [0.64071, 0.31865],
    [0.64583, 0.29469],
    [0.65095, 0.27423],
    [0.65607, 0.25777],
    [0.66119, 0.24572],
    [0.66631, 0.23837],
    [0.67143, 0.23589],
    [0.67655, 0.23837],
    [0.68167, 0.24572],
    [0.68679, 0.25777],
    [0.6919, 0.27423],
    [0.69702, 0.29469],
    [0.70214, 0.31865],
    [0.70726, 0.3455],
    [0.71238, 0.37461],
    [0.7175, 0.40524],
    [0.72262, 0.43664],
    [0.72774, 0.46805],
    [0.73286, 0.49868],
    [0.73798, 0.52778],
    [0.7431, 0.55464],
    [0.74821, 0.57859],
    [0.75333, 0.59905],
    [0.75845, 0.61551],
    [0.76357, 0.62756],
    [0.76869, 0.63492],
    [0.77381, 0.63739],
  ] as Point[],
} as const

/** Rendered image aspect (width / height). */
export const RAIL_ASPECT = 3

/** Where the two decisions leave the gate, in the same image space. */
export const outcomes = {
  authorized: [0.915, 0.44] as Point,
  review: [0.915, 0.84] as Point,
}

export type StageKind = "algorithm" | "ai" | "integrity"

export type Stage = {
  id: string
  index: string
  name: string
  /** How the stage works, in a few words. */
  method: string
  kind: StageKind
}

/** The five matcher stages on the steel rail, in the order the pipeline runs them. */
export const algorithmStages: Stage[] = [
  { id: "normalize", index: "01", name: "Normalize", method: "Canonical references, names, integer cents", kind: "algorithm" },
  { id: "duplicates", index: "02", name: "Duplicate check", method: "SHA-256 row hash", kind: "algorithm" },
  { id: "exact", index: "03", name: "Exact match", method: "Indexed lookups", kind: "algorithm" },
  { id: "fuzzy", index: "04", name: "Fuzzy match", method: "Token-set similarity ≥ 88", kind: "algorithm" },
  { id: "split", index: "05", name: "Split payments", method: "Up to 4 records, 500 checks", kind: "algorithm" },
]

export const aiStages: Stage[] = [
  { id: "investigate", index: "06", name: "AI investigation", method: "Proposes an allocation from the records", kind: "ai" },
  { id: "verify", index: "07", name: "AI verification", method: "Independently checks the cited records", kind: "ai" },
]

export const integrityStage: Stage = {
  id: "integrity",
  index: "08",
  name: "Integrity checks",
  method: "Integer-cent arithmetic, evidence, allocations",
  kind: "integrity",
}

export type RouteId = "fast" | "ai"

/** One stop or pass on a route. `at` is a station key; `text` is the readout while it is current. */
export type RouteStep = {
  at: "start" | "station0" | "station1" | "station2" | "station3" | "station4" | "bypass" | "investigator" | "verifier" | "gate" | "outcome"
  /** Pause here, in milliseconds. 0 means the chip glides through. */
  hold: number
  title: string
  text: string
  /** Shown in the readout's token column while this step is current. */
  tokens: "none" | "agents"
}

export type Route = {
  id: RouteId
  label: string
  chip: string
  outcome: "authorized" | "review"
  /** A short, honest note on where the case comes from. */
  source: string
  steps: RouteStep[]
  summary: string
}

export const routes: Route[] = [
  {
    id: "fast",
    label: "Fast route",
    chip: "INV-95724 · $68.00",
    outcome: "authorized",
    source: "Synthetic v1 record. Recorded deterministic result.",
    summary:
      "Synthetic record INV-95724 for $68.00 is normalized, has no duplicate, and matches bank, ledger and invoice exactly. It skips both AI agents and the integrity checks authorize it. No model is called.",
    steps: [
      { at: "start", hold: 0, title: "Three records arrive", text: "Bank, ledger and invoice rows for INV-95724.", tokens: "none" },
      { at: "station0", hold: 0, title: "01 Normalize", text: "References, names and amounts in one canonical form.", tokens: "none" },
      { at: "station1", hold: 0, title: "02 Duplicate check", text: "Each row is hashed. No copy found.", tokens: "none" },
      {
        at: "station2",
        hold: 900,
        title: "03 Exact match",
        text: "All three agree at $68.00 on the same day. Exact trio.",
        tokens: "none",
      },
      { at: "bypass", hold: 0, title: "Settled by rules", text: "Both AI agents are skipped.", tokens: "none" },
      { at: "gate", hold: 900, title: "08 Integrity checks", text: "Totals recomputed from the source rows. Passed.", tokens: "none" },
      { at: "outcome", hold: 1500, title: "Authorized", text: "Resolved automatically, with no model call.", tokens: "none" },
    ],
  },
  {
    id: "ai",
    label: "Selective AI route",
    chip: "Unresolved case",
    outcome: "review",
    source: "Illustrative case. Not a recorded model result.",
    summary:
      "An illustrative case the five rule stages cannot settle goes to the AI investigator, which proposes an allocation, then to a separate AI verifier that checks the cited records. The integrity checks still recompute the cents; when the evidence does not hold, the case goes to a person.",
    steps: [
      { at: "start", hold: 0, title: "A harder case arrives", text: "Records the rules may not be able to prove.", tokens: "none" },
      { at: "station0", hold: 0, title: "01 Normalize", text: "Canonical form, as for every record.", tokens: "none" },
      { at: "station1", hold: 0, title: "02 Duplicate check", text: "Hashed. No copy found.", tokens: "none" },
      { at: "station2", hold: 0, title: "03 Exact match", text: "No unique exact trio.", tokens: "none" },
      { at: "station3", hold: 0, title: "04 Fuzzy match", text: "No name match clears the threshold.", tokens: "none" },
      { at: "station4", hold: 300, title: "05 Split payments", text: "No combination within the bounded search.", tokens: "none" },
      {
        at: "investigator",
        hold: 1000,
        title: "06 AI investigation",
        text: "Proposes an allocation. It may not invent records or amounts.",
        tokens: "agents",
      },
      {
        at: "verifier",
        hold: 1000,
        title: "07 AI verification",
        text: "A separate call checks the cited records. The proposal is not proof.",
        tokens: "agents",
      },
      {
        at: "gate",
        hold: 1000,
        title: "08 Integrity checks",
        text: "Recomputes the cents. Agreement between agents is not proof.",
        tokens: "none",
      },
      { at: "outcome", hold: 1500, title: "Human review", text: "The evidence does not hold, so a person decides.", tokens: "none" },
    ],
  },
]

export const philosophy = ["AI when necessary.", "Algorithms when sufficient.", "Financial integrity always."] as const
