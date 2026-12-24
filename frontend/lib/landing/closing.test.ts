import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { recordedRuns } from "../benchmarks/recorded.ts"
import { recordedRun } from "./hero-data.ts"
import { recordedRow, recordedSource } from "./closing.ts"

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")
const value = (label: string) => recordedRow.find((item) => item.label === label)?.value

test("the recorded row matches the deterministic run", () => {
  const run = recordedRuns.find((r) => r.id === "deterministic-v1")
  assert.ok(run)
  assert.match(read("docs/integrity.md"), new RegExp(`authorized ${value("Authorized by rules")} deterministic settlements`))
  assert.equal(value("Authorized by rules"), recordedRun.autoResolved)
  assert.equal(`${value("Escalated to a person")} decisions`, run.escalation)
  assert.equal(value("Escalated to a person"), recordedRun.escalated)
  assert.equal(String(value("Integrity violations")), run.integrity)
  assert.equal(String(value("Unaccounted records")), run.unaccounted)
})

test("the row covers every decision in the run and says where it comes from", () => {
  // 16 authorized plus 14 escalated are the 30 decisions the hero dashboard splits.
  assert.equal(recordedRow.length, 4)
  assert.equal(
    (value("Authorized by rules") ?? 0) + (value("Escalated to a person") ?? 0),
    recordedRun.autoResolved + recordedRun.escalated,
  )
  assert.match(recordedSource, /synthetic v1/)
  assert.match(recordedSource, /Not a bank result/)
})
