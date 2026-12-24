import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { invariants, routes, scenarios, terracesAnchors } from "./resilience.ts"

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")

test("every event a step names is one the backend emits", () => {
  const source = ["backend/app/resilience/routing.py", "backend/app/orchestrator/machine.py"].map(read).join("\n")
  for (const s of scenarios) {
    for (const step of s.steps) {
      if (step.event) assert.match(source, new RegExp(`"${step.event}"`), `${s.label}: ${step.event}`)
    }
  }
})

test("the routes follow the router's order and limits", () => {
  const routing = read("backend/app/resilience/routing.py")
  const order = [
    "self.primary,",
    'self.session.mode = "FALLBACK_MODEL"',
    'self.session.mode = "SECONDARY_PROVIDER"',
    'self.session.mode = "DETERMINISTIC_ONLY"',
  ]
  const at = order.map((needle) => routing.indexOf(needle))
  assert.ok(
    at.every((i) => i > 0),
    "router branches found",
  )
  assert.deepEqual(
    [...at].sort((a, b) => a - b),
    at,
    "primary, fallback model, secondary, deterministic",
  )
  // The fallback model is tried only after invalid_model.
  assert.match(routing, /self\._last == "invalid_model"/)
  assert.deepEqual(
    routes.map((r) => r.id),
    ["primary", "fallback", "secondary", "rules"],
  )
  assert.match(read("backend/app/resilience/retry.py"), /max_attempts: int = 3/)
  assert.match(read("backend/app/resilience/session.py"), /breaker_threshold: int = 3/)
  assert.match(routes[0].note, /3 attempts/)
  assert.match(routes[0].note, /after 3 failures/)
  assert.match(read("backend/app/llm_client/gemini.py"), /value > 120/)
})

test("each scenario follows its chaos runner configuration and recorded mode", () => {
  const runner = read("eval/chaos/runner.py")
  const lab = read("docs/chaos-lab.md")
  for (const s of scenarios) {
    assert.match(runner, new RegExp(`name == "${s.runner}"`), s.runner)
    // The recorded mode for this runner, from the fixture table.
    assert.match(lab, new RegExp(`\\| ${s.runner} \\| [a-z]+ \\| ${s.mode} \\|`), `${s.runner} mode`)
    assert.equal(s.steps.at(-1)?.at, "gate", `${s.label} ends at the gate`)
  }
  const by = Object.fromEntries(scenarios.map((s) => [s.runner, s]))
  // Only the outage scenarios configure a secondary; only the faults that fail every call skip to it.
  assert.match(runner, /name == "primary_outage":[\s\S]*?session\.secondary = SchemaProvider\(\)/)
  assert.match(runner, /name == "all_providers_unavailable":[\s\S]*?session\.secondary = RaisingProvider\("unavailable"\)/)
  assert.ok(by.primary_outage.steps.some((st) => st.at === "secondary" && st.set?.secondary === "answered"))
  assert.ok(by.all_providers_unavailable.steps.some((st) => st.at === "rules"))
  for (const id of ["temporary_timeout", "rate_limit", "interrupted_run"]) {
    assert.ok(!by[id].steps.some((st) => st.at === "secondary" || st.at === "rules"), `${id} stays on the primary`)
  }
  // The interrupted run stops after the investigator.
  assert.match(runner, /name == "interrupted_run":\s*\n\s*session\.interrupt_stage = "after_investigator"/)
})

test("every recorded figure appears in the chaos lab", () => {
  const lab = read("docs/chaos-lab.md")
  for (const figure of [
    "1.038 ms",
    "3.750 ms",
    "3.816 ms, 20 failovers",
    "3.291 ms",
    "7.380 ms",
    "22/25",
    "16 authorized deterministic settlements",
  ]) {
    assert.ok(lab.includes(figure), figure)
  }
  for (const s of scenarios) {
    for (const ms of s.recorded.match(/\d+\.\d+ ms/g) ?? []) assert.ok(lab.includes(ms), `${s.label}: ${ms}`)
  }
  assert.match(lab, /wrongful auto 0, integrity violations 0, and unaccounted 0/)
  assert.deepEqual(
    invariants.map((i) => i.value),
    ["16", "0", "0", "0"],
  )
  const outage = scenarios.find((s) => s.runner === "primary_outage")!
  assert.match(outage.recorded, /not a verified live second provider/)
})

test("the overlay positions match the render's anchors", () => {
  const file = JSON.parse(read("frontend/scripts/sculptures/terraces-anchors.json"))
  assert.deepEqual(terracesAnchors, file)
  assert.equal(terracesAnchors.treads.length, 3)
  const ys = [...terracesAnchors.treads.map((t) => t.stop[1]), terracesAnchors.floor.stop[1]]
  assert.deepEqual(
    [...ys].sort((a, b) => a - b),
    ys,
    "each route sits lower than the one before",
  )
})
