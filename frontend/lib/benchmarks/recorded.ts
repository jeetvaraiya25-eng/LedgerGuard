/** Recorded evaluation results. These are not live scores and they are not a product claim. */

export type RecordedRun = {
  id: string
  name: string
  kind: "Deterministic matching" | "Single-agent reconciliation" | "Multi-agent reconciliation" | "Exact reference" | "Abstain reference"
  source: string
  split: "development" | "fixture"
  provider: "none" | "fake" | "live-gemini"
  scenario: string
  coverage: string
  allocationPrecision: string
  allocationRecall: string
  f1: string
  wrongful: string
  integrity: string
  unaccounted: string
  escalation: string
  latency: string
  tokens: string
  limitation: string
}

export const recordedRuns: RecordedRun[] = [
  {
    id: "deterministic-v1",
    name: "Deterministic matcher",
    kind: "Deterministic matching",
    source: "eval/datasets/v1, docs/matching.md",
    split: "development",
    provider: "none",
    scenario: "22/25",
    coverage: "13/25",
    allocationPrecision: "76/76",
    allocationRecall: "76/79",
    f1: "152/155",
    wrongful: "0/25",
    integrity: "0",
    unaccounted: "0",
    escalation: "14 decisions",
    latency: "0.006–0.008 s reconciliation, three repeats",
    tokens: "No model",
    limitation: "Synthetic development sample. Holdout was not used. Not a bank result.",
  },
  {
    id: "single-agent-v1",
    name: "Single agent, fake provider",
    kind: "Single-agent reconciliation",
    source: "docs/agents.md",
    split: "development",
    provider: "fake",
    scenario: "22/25",
    coverage: "13/25",
    allocationPrecision: "Same authorized set as deterministic",
    allocationRecall: "Not separately improved",
    f1: "Not separately improved",
    wrongful: "0/25",
    integrity: "0",
    unaccounted: "0",
    escalation: "Human review or insufficient evidence",
    latency: "Matcher time dominates a 0.0021 s fake multi-agent pass",
    tokens: "8 calls, 80 input, 40 output. Fake script, not Gemini.",
    limitation: "The fake run did not improve the deterministic score and did not authorize a new settlement. Cost is unavailable.",
  },
  {
    id: "multi-agent-v1",
    name: "Multi agent, fake provider",
    kind: "Multi-agent reconciliation",
    source: "docs/agents.md",
    split: "development",
    provider: "fake",
    scenario: "22/25",
    coverage: "13/25",
    allocationPrecision: "Same authorized set as deterministic",
    allocationRecall: "Not separately improved",
    f1: "Not separately improved",
    wrongful: "0/25",
    integrity: "0",
    unaccounted: "0",
    escalation: "Human review or insufficient evidence",
    latency: "0.0021 s for one fake multi-agent pass",
    tokens: "8 calls, 80 input, 40 output. Fake script, not Gemini.",
    limitation: "Fake-provider agreement is not evidence of live AI accuracy.",
  },
  {
    id: "exact-v1",
    name: "Exact-match reference",
    kind: "Exact reference",
    source: "eval/baselines/v1-exact/results.json",
    split: "development",
    provider: "none",
    scenario: "4/25",
    coverage: "4/25",
    allocationPrecision: "21/21",
    allocationRecall: "21/79",
    f1: "42/100",
    wrongful: "0/25",
    integrity: "0",
    unaccounted: "0",
    escalation: "High, by design of a narrow matcher",
    latency: "0.120 ms harness duration",
    tokens: "No model",
    limitation: "This reference adapter is not the production matcher.",
  },
  {
    id: "abstain-v1",
    name: "Abstain reference",
    kind: "Abstain reference",
    source: "eval/baselines/v1-abstain/results.json",
    split: "development",
    provider: "none",
    scenario: "0/25",
    coverage: "0/25",
    allocationPrecision: "Unavailable (no predicted links)",
    allocationRecall: "0/79",
    f1: "0/79",
    wrongful: "0/25",
    integrity: "0",
    unaccounted: "0",
    escalation: "15/15 unnecessary on the reference definition",
    latency: "0.071 ms harness duration",
    tokens: "No model",
    limitation: "A zero wrongful rate with zero coverage is not a successful reconciler.",
  },
]

export const liveLimitations = [
  "One live Gemini smoke call and a 10-record comparison succeeded on gemini-3.5-flash. The comparison did not improve the deterministic scores.",
  "A 13-record live fixture stayed at 2/4 after a rate limit. Cost is unavailable.",
  "The secondary provider was not configured, so live independent failover is unverified.",
  "Local persistence timings from Phase 12 are database and matcher time with model_call_limit 0. They are not hosted performance and they are not model latency.",
]
