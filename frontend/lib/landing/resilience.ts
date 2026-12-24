/**
 * The landing page's resilience section: the failover terraces and five recorded fault
 * scenarios replayed on them.
 *
 * The routes and their order come from backend/app/resilience/routing.py: the primary model
 * with retries, a fallback model on the same provider only after invalid_model, a secondary
 * provider only when one is configured, then deterministic decisions. Every event name is one
 * the backend emits. Every figure is a recorded chaos run in docs/chaos-lab.md, on a fake
 * provider; nothing here calls a model. resilience.test.ts checks these against the source.
 */

export type RouteId = "primary" | "fallback" | "secondary" | "rules"

export type Route = { id: RouteId; index: string; name: string; note: string }

export const routes: Route[] = [
  { id: "primary", index: "01", name: "Primary model", note: "Up to 3 attempts with backoff. The breaker opens after 3 failures." },
  { id: "fallback", index: "02", name: "Fallback model", note: "Same provider. Used only after invalid_model." },
  { id: "secondary", index: "03", name: "Secondary provider", note: "Only when one is configured." },
  { id: "rules", index: "04", name: "Deterministic only", note: "The floor. Rules keep their decisions; nothing is invented." },
]

/** Where the request puck is: a route's tread or floor, above the primary, or on the gate. */
export type Station = RouteId | "entry" | "gate"

export type RouteState = "idle" | "active" | "failed" | "answered" | "skipped" | "paused"

export type Step = {
  at: Station
  /** The state each touched route takes from this step on. */
  set?: Partial<Record<RouteId, RouteState>>
  /** The puck as it rests here. */
  puck?: "moving" | "failed" | "answered" | "ghost"
  /** Pass over a route without landing on it (the fallback model when it does not apply). */
  arc?: boolean
  title: string
  text: string
  /** The backend event this step stands for, as resilience/events.py names it. */
  event?: string
}

export type Mode = "NORMAL" | "SECONDARY_PROVIDER" | "DETERMINISTIC_ONLY"

export type Scenario = {
  id: string
  label: string
  /** The chaos runner scenario the replay follows (eval/chaos/runner.py). */
  runner: string
  mode: Mode
  steps: Step[]
  /** The recorded result, as docs/chaos-lab.md gives it. */
  recorded: string
  source: string
}

const gate = (text: string): Step => ({
  at: "gate",
  puck: "answered",
  title: "Checked by the integrity gate",
  text,
})

export const scenarios: Scenario[] = [
  {
    id: "timeout",
    label: "Provider timeout",
    runner: "temporary_timeout",
    mode: "NORMAL",
    steps: [
      {
        at: "primary",
        set: { primary: "active" },
        title: "Request to the primary model",
        text: "One investigation, one call budget.",
        event: "provider_request_started",
      },
      {
        at: "primary",
        set: { primary: "failed" },
        puck: "failed",
        title: "Attempt 1 timed out",
        text: "No usable answer before the local deadline.",
        event: "provider_request_failed",
      },
      {
        at: "primary",
        set: { primary: "active" },
        title: "Retry with backoff",
        text: "The same request, inside the same budget. A retry does not get a fresh one.",
        event: "retry_scheduled",
      },
      {
        at: "primary",
        set: { primary: "answered" },
        puck: "answered",
        title: "Attempt 2 answered",
        text: "The run stays in NORMAL mode.",
        event: "retry_completed",
      },
      gate("The answer is only a proposal. It is authorized only if the deterministic checks pass."),
    ],
    recorded:
      "Simulated test, 13 records: a temporary timeout finished in NORMAL mode after one retry, in 1.038 ms. A permanent timeout finished DETERMINISTIC_ONLY. Wrongful automatic resolutions stayed 0.",
    source: "Recorded chaos run · fake provider · fixture, seed 7",
  },
  {
    id: "rate-limit",
    label: "Rate limit",
    runner: "rate_limit",
    mode: "NORMAL",
    steps: [
      {
        at: "primary",
        set: { primary: "active" },
        title: "Request to the primary model",
        text: "One investigation, one call budget.",
        event: "provider_request_started",
      },
      {
        at: "primary",
        set: { primary: "failed" },
        puck: "failed",
        title: "Rate limited",
        text: "A Retry-After of up to 120 seconds is honoured if it fits the deadline.",
        event: "provider_request_failed",
      },
      {
        at: "primary",
        set: { primary: "active" },
        title: "Retry with backoff",
        text: "The financial checks are not relaxed to get past the limit.",
        event: "retry_scheduled",
      },
      {
        at: "primary",
        set: { primary: "answered" },
        puck: "answered",
        title: "The retry answered",
        text: "The run stays in NORMAL mode.",
        event: "retry_completed",
      },
      gate("Unsupported cases still stay unresolved for a person."),
    ],
    recorded: "Sample run: rate limiting finished in NORMAL mode in 3.750 ms. Scenario accuracy stayed 22/25.",
    source: "Recorded chaos run · fake provider · synthetic v1, seed 7",
  },
  {
    id: "outage",
    label: "Primary provider outage",
    runner: "primary_outage",
    mode: "SECONDARY_PROVIDER",
    steps: [
      {
        at: "primary",
        set: { primary: "active" },
        title: "Request to the primary model",
        text: "One investigation, one call budget.",
        event: "provider_request_started",
      },
      {
        at: "primary",
        set: { primary: "failed" },
        puck: "failed",
        title: "The primary is unavailable",
        text: "This route is closed for the call.",
        event: "provider_request_failed",
      },
      {
        at: "fallback",
        arc: true,
        set: { fallback: "skipped" },
        title: "Fallback model not used",
        text: "It applies only when the model is not found, and switching models is no defence against an outage.",
      },
      {
        at: "secondary",
        set: { secondary: "active" },
        title: "Switched to the secondary provider",
        text: "In this run a second fake provider. Failover does not reset the budget.",
        event: "provider_switched",
      },
      {
        at: "secondary",
        set: { secondary: "answered" },
        puck: "answered",
        title: "The secondary answered",
        text: "Mode SECONDARY_PROVIDER.",
      },
      gate("Failover does not skip the gate. Earlier authorizations stay protected."),
    ],
    recorded:
      "Sample run: mode SECONDARY_PROVIDER, 20 failovers, 3.816 ms. Accuracy stayed 22/25. This simulated failover is not a verified live second provider.",
    source: "Recorded chaos run · fake provider · synthetic v1, seed 7",
  },
  {
    id: "all-down",
    label: "All providers unavailable",
    runner: "all_providers_unavailable",
    mode: "DETERMINISTIC_ONLY",
    steps: [
      {
        at: "primary",
        set: { primary: "active" },
        title: "Request to the primary model",
        text: "One investigation, one call budget.",
        event: "provider_request_started",
      },
      {
        at: "primary",
        set: { primary: "failed" },
        puck: "failed",
        title: "The primary is unavailable",
        text: "This route is closed for the call.",
        event: "provider_request_failed",
      },
      {
        at: "fallback",
        arc: true,
        set: { fallback: "skipped" },
        title: "Fallback model not used",
        text: "It applies only when the model is not found.",
      },
      {
        at: "secondary",
        set: { secondary: "active" },
        title: "Switched to the secondary provider",
        text: "The last configured model route.",
        event: "provider_switched",
      },
      {
        at: "secondary",
        set: { secondary: "failed" },
        puck: "failed",
        title: "The secondary is unavailable too",
        text: "No model path is left for this run.",
        event: "provider_request_failed",
      },
      {
        at: "rules",
        set: { rules: "answered" },
        title: "Deterministic only",
        text: "Later cases are not sent to a model. No verifier verdict is invented.",
        event: "deterministic_fallback_activated",
      },
      gate("Cases the rules cannot prove stay unresolved for a person."),
    ],
    recorded: "Sample run: mode DETERMINISTIC_ONLY, 3.291 ms. Accuracy stayed 22/25. Unaccounted records stayed 0.",
    source: "Recorded chaos run · fake provider · synthetic v1, seed 7",
  },
  {
    id: "interrupted",
    label: "Interrupted execution",
    runner: "interrupted_run",
    mode: "NORMAL",
    steps: [
      {
        at: "primary",
        set: { primary: "active" },
        title: "Investigator call",
        text: "One investigation, one call budget.",
        event: "provider_request_started",
      },
      {
        at: "primary",
        set: { primary: "paused" },
        puck: "ghost",
        title: "The run stops after the investigator",
        text: "The checkpoint saved after the investigator holds its proposal and the calls already counted.",
        event: "checkpoint_created",
      },
      {
        at: "primary",
        set: { primary: "active" },
        title: "Resumed from the checkpoint",
        text: "checkpoint-v1, JSON. A bad fingerprint, schema or file is rejected.",
        event: "checkpoint_restored",
      },
      {
        at: "primary",
        set: { primary: "answered" },
        puck: "answered",
        title: "Verifier, then the gate",
        text: "The investigator call is not spent again.",
        event: "investigation_resumed",
      },
      gate("Restored work goes through the gate again. Grants in a checkpoint are not trusted."),
    ],
    recorded:
      "Sample run: the interrupted run finished in NORMAL mode in 7.380 ms. Accuracy stayed 22/25. Wrongful automatic resolutions stayed 0.",
    source: "Recorded chaos run · fake provider · synthetic v1, seed 7",
  },
]

/** What every scenario recorded on synthetic v1 kept (docs/chaos-lab.md). */
export const invariants = [
  { value: "16", label: "Deterministic authorizations kept" },
  { value: "0", label: "Wrongful automatic resolutions" },
  { value: "0", label: "Integrity violations" },
  { value: "0", label: "Unaccounted records" },
]
export const invariantSource =
  "Each scenario recorded on synthetic v1 (100 records, seed 7, fake provider) kept these. Nothing on this page calls a provider."

export type Point = [number, number]
export type Quad = [Point, Point, Point, Point]
export type TreadAnchor = { top: Quad; stop: Point; lip: Point; fin: [number, number, number, number] }
export type TerracesAnchors = {
  treads: TreadAnchor[]
  floor: { top: Quad; stop: Point; lip: Point }
  gate: Point
  plinthFront: [Point, Point]
  entry: Point
  puckWidth: number
}

/** Written by scripts/sculptures/render_sculptures.py (terraces-anchors.json). */
export const terracesAnchors = {
  treads: [
    {
      top: [
        [0.12738, 0.17225],
        [0.25574, 0.18358],
        [0.3145, 0.16383],
        [0.19367, 0.15425],
      ],
      stop: [0.20393, 0.16183],
      lip: [0.25668, 0.18444],
      fin: [0.24235, 0.08408, 0.31915, 0.19035],
    },
    {
      top: [
        [0.28204, 0.30464],
        [0.42396, 0.3233],
        [0.47069, 0.29083],
        [0.33823, 0.27516],
      ],
      stop: [0.36019, 0.29248],
      lip: [0.42556, 0.3247],
      fin: [0.41146, 0.20918, 0.47545, 0.33009],
    },
    {
      top: [
        [0.45003, 0.44844],
        [0.60746, 0.4757],
        [0.6398, 0.42834],
        [0.4942, 0.40561],
      ],
      stop: [0.52979, 0.43429],
      lip: [0.60984, 0.47776],
      fin: [0.59485, 0.34471, 0.64626, 0.48251],
    },
  ],
  floor: {
    top: [
      [0.62199, 0.63647],
      [0.84586, 0.6867],
      [0.86037, 0.60062],
      [0.65998, 0.56103],
    ],
    stop: [0.71611, 0.61326],
    lip: [0.86361, 0.70215],
  },
  gate: [0.5064, 0.70965],
  plinthFront: [
    [0.08732, 0.6556],
    [0.91863, 0.8874],
  ],
  entry: [0.19886, 0.03405],
  puckWidth: 0.03823,
} as TerracesAnchors

export const TERRACES_ASPECT = 1.75
