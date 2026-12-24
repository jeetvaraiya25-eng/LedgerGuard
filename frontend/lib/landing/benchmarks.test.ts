import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { recordedRuns } from "../benchmarks/recorded.ts"
import { benchCases, bladesAnchors, figures, misses, modes } from "./benchmarks.ts"

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")

type Row = { scenario_type: string; evaluated: number; correct: number; wrongful_auto_resolutions: number }

test("the 25 cases follow the harness breakdown and the exact-match reference's scores", () => {
  const exact = JSON.parse(read("eval/baselines/v1-exact/results.json"))
  const rows = exact.scenario_breakdown as Row[]
  const expanded = rows.flatMap((r) => Array.from({ length: r.evaluated }, (_, k) => ({ type: r.scenario_type, correct: k < r.correct })))
  assert.equal(benchCases.length, 25)
  assert.deepEqual(
    benchCases.map((c) => c.type),
    expanded.map((r) => r.type),
  )
  assert.deepEqual(
    benchCases.map((c) => c.exact),
    expanded.map((r) => r.correct),
  )
  assert.equal(exact.metrics.scenario_accuracy.numerator, 4)
  assert.equal(benchCases.filter((c) => c.exact).length, modes[0].correct)
})

test("the deterministic column is the recorded run in docs/matching.md", () => {
  const doc = read("docs/matching.md")
  assert.match(doc, /\| Scenario accuracy \| 22\/25 \| 4\/25 \| 0\/25 \|/)
  assert.match(doc, /0\/1 partial payment, amount discrepancy, and unmatched\./)
  assert.equal(benchCases.filter((c) => c.rules).length, modes[1].correct)
  assert.deepEqual(
    benchCases.filter((c) => !c.rules).map((c) => c.type),
    misses.map((m) => m.type),
  )
  // Every case the exact reference gets, the rules also get.
  assert.ok(benchCases.every((c) => !c.exact || c.rules))
  // The misses were escalated, not settled: wrongful automatic resolutions stayed 0/25.
  assert.match(doc, /\| Wrongful auto \/ all cases \| 0\/25 \|/)
  assert.match(doc, /Escalate a cash-versus-invoice shortfall without choosing partial payment or amount discrepancy/)
  assert.match(doc, /Completely unmatched rows are escalated one record at a time\. They are not given the unmatched label\./)
})

test("every figure matches the recorded deterministic run", () => {
  const run = recordedRuns.find((r) => r.id === "deterministic-v1")!
  const doc = read("docs/matching.md")
  const ratio = Object.fromEntries(figures.map((f) => [f.label, f.ratio]))
  assert.equal(ratio["Allocation precision"], run.allocationPrecision)
  assert.equal(ratio["Allocation recall"], run.allocationRecall)
  assert.equal(ratio["Allocation F1"], run.f1)
  assert.equal(ratio["Wrongful auto-resolutions"], run.wrongful)
  assert.equal(run.unaccounted, "0")
  assert.equal(run.tokens, "No model")
  for (const r of ["76/76", "76/79", "152/155"]) assert.ok(doc.includes(r), r)
  const pct = (a: number, b: number) => `${((a / b) * 100).toFixed(2).replace(/\.00$/, "")}%`
  assert.equal(figures[0].value, pct(76, 76))
  assert.equal(figures[1].value, pct(76, 79))
  assert.equal(figures[2].value, pct(152, 155))
})

test("the overlay boxes match the render's anchors and never overlap", () => {
  const file = JSON.parse(read("frontend/scripts/sculptures/blades-anchors.json"))
  assert.deepEqual(bladesAnchors, file)
  assert.equal(bladesAnchors.blades.length, 25)
  for (let i = 1; i < 25; i++) assert.ok(bladesAnchors.blades[i][0] >= bladesAnchors.blades[i - 1][2], `blade ${i}`)
})
