import assert from "node:assert/strict"
import { readdirSync, readFileSync } from "node:fs"
import { test } from "node:test"

import { engineCases } from "./engine-cases.ts"
import { algorithmStages, railAnchors, routes } from "./workflow.ts"

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")

test("the rule stages follow the matcher's pipeline order", () => {
  const doc = read("backend/app/matching/pipeline.py")
  const order = [
    "1. Validate and normalize",
    "2. Exact duplicate clusters",
    "3. Unique exact trios",
    "5. Unique fuzzy",
    "6. Unique split",
  ].map((step) => doc.indexOf(step))
  assert.ok(
    order.every((at) => at >= 0),
    "every stage is named in the pipeline docstring",
  )
  assert.deepEqual(
    [...order].sort((a, b) => a - b),
    order,
    "the pipeline runs them in the shown order",
  )
  assert.deepEqual(
    algorithmStages.map((stage) => stage.index),
    ["01", "02", "03", "04", "05"],
  )
})

test("stage methods match the matcher's code and limits", () => {
  const config = read("backend/app/matching/config.py")
  assert.match(config, /party_threshold: float = 88\.0/)
  assert.match(config, /max_subset_size: int = 4\b/)
  assert.match(config, /max_subset_checks: int = 500\b/)
  assert.match(read("backend/app/matching/validate.py"), /hashlib\.sha256/)
  assert.match(read("backend/app/matching/pipeline.py"), /token_set_ratio/)
  const methods = algorithmStages.map((stage) => stage.method).join(" ")
  assert.match(methods, /SHA-256/)
  assert.match(methods, /≥ 88/)
  assert.match(methods, /4 records, 500 checks/)
})

test("the rule stages and the integrity gate never call a model", () => {
  for (const folder of ["backend/app/matching", "backend/app/integrity"]) {
    for (const name of readdirSync(new URL(`${folder}/`, repoRoot))) {
      if (!name.endsWith(".py")) continue
      const source = read(`${folder}/${name}`)
      assert.doesNotMatch(source, /llm_client|gemini|app\.agents/i, `${folder}/${name} imports no model client`)
    }
  }
})

test("a verified AI proposal still has to pass the integrity policy", () => {
  const policy = read("backend/app/integrity/policy.py")
  assert.match(policy, /require_verifier and verifier_verdict != "SUPPORTED"/)
  assert.match(policy, /verifier_is_not_proof/)
  assert.match(read("backend/app/agents/schemas.py"), /Do not treat the investigator summary as proof/)
  assert.match(read("backend/app/orchestrator/budget.py"), /Hitting a limit escalates the remaining cases/)
})

test("deterministic settlements pass through the integrity gate too", () => {
  assert.match(read("backend/app/integrity/engine.py"), /Deterministic settlement authorized\./)
  assert.match(read("backend/app/orchestrator/machine.py"), /gate_deterministic\(/)
})

test("the fast route replays a recorded exact-trio authorization", () => {
  const fast = routes.find((route) => route.id === "fast")
  const exact = engineCases.find((item) => item.rule === "exact_trio")
  assert.ok(fast && exact)
  assert.equal(exact.outcome, "authorized")
  assert.ok(exact.records.every((record) => record.reference === "INV-95724" && record.amountCents === 6_800))
  assert.equal(fast.chip, "INV-95724 · $68.00")
  assert.equal(fast.outcome, "authorized")
  assert.ok(
    fast.steps.every((step) => step.tokens === "none"),
    "the fast route never reaches an agent",
  )
})

test("the AI route is labelled as illustrative", () => {
  const ai = routes.find((route) => route.id === "ai")
  assert.ok(ai)
  assert.match(ai.source, /Illustrative/)
  assert.match(ai.source, /Not a recorded model result/)
})

test("overlay anchors match the rendered sculpture", () => {
  const rendered = JSON.parse(read("frontend/scripts/sculptures/rail-anchors.json")) as Record<string, number[] | number[][]>
  const close = (a: number, b: number) => Math.abs(a - b) < 1e-4
  assert.ok(close(railAnchors.rail, (rendered.station0 as number[])[1]))
  railAnchors.stations.forEach((x, k) => assert.ok(close(x, (rendered[`station${k}`] as number[])[0])))
  assert.ok(close(railAnchors.gate[0], (rendered.gate as number[])[0]))
  assert.ok(close(railAnchors.investigator[0], (rendered.investigator as number[])[0]))
  assert.ok(close(railAnchors.verifier[0], (rendered.verifier as number[])[0]))
  const arch = rendered.arch as number[][]
  assert.equal(arch.length, railAnchors.arch.length)
  arch.forEach(([x, y], i) => assert.ok(close(x, railAnchors.arch[i][0]) && close(y, railAnchors.arch[i][1])))
})
