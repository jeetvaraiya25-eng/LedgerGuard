import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { engineCases } from "./engine-cases.ts"
import { checks, columnAnchors, integrityCases, recordOf } from "./integrity.ts"

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")

type Raw = { reference: string; amount_cents: number; source_type: string; currency: string }
const inputs = ["bank", "ledger", "invoices"].flatMap(
  (name) => (JSON.parse(read(`eval/datasets/v1/inputs/${name}.json`)) as { records: Raw[] }).records,
)
const sourceOf = { "Bank statement": "bank_statement", Ledger: "ledger", Invoice: "invoice" } as const

test("every failure code a check stands for is one the integrity policy returns", () => {
  const policy = read("backend/app/integrity/policy.py")
  for (const check of checks) {
    for (const code of check.codes) assert.match(policy, new RegExp(`failed=\\["${code}"\\]`), `${check.name}: ${code}`)
  }
  assert.deepEqual(
    checks.map((k) => k.index),
    ["01", "02", "03", "04", "05", "06"],
  )
})

test("the structural checks run in the order the arc shows them", () => {
  const policy = read("backend/app/integrity/policy.py")
  const order = [
    'failed=["blocked_record"]',
    'failed=["currency"]',
    'failed=["unbalanced_sources"]',
    'failed=["direction"]',
    'failed=["over_allocation"]',
  ].map((s) => policy.indexOf(s))
  assert.ok(order.every((i) => i >= 0))
  assert.deepEqual(
    [...order].sort((a, b) => a - b),
    order,
  )
  // Evidence (the pattern rules) runs after every structural check.
  assert.ok(policy.indexOf("pattern = _pattern(") > policy.indexOf("structural = _structural("))
})

test("only the gate authorizes, AI agreement is not proof, and authorization is not a payment", () => {
  const engine = read("backend/app/integrity/engine.py")
  assert.match(engine, /Only this module turns a proposal into an authorized resolution/)
  assert.match(engine, /Re-check automatic matcher decisions/)
  assert.match(engine, /No payment was sent/)
  assert.match(engine, /Two eligible proposals that need the same record are both withheld/)
  const policy = read("backend/app/integrity/policy.py")
  assert.match(policy, /Model agreement and matcher scores are not inputs/)
  assert.match(policy, /verifier_is_not_proof/)
  assert.match(read("backend/app/integrity/__init__.py"), /It does not call a model/)
})

test("every row shown is a synthetic v1 input row", () => {
  for (const c of integrityCases) {
    for (const row of c.rows) {
      const hit = inputs.find(
        (r) => r.reference === row.reference && r.source_type === sourceOf[row.source] && r.amount_cents === row.amountCents,
      )
      assert.ok(hit, `${c.id}: ${row.source} ${row.reference} ${row.amountCents}`)
      assert.equal(hit.currency, "USD")
    }
  }
})

test("each case's verdict is the one the probe script asserts against the real gate", () => {
  const probe = read("frontend/scripts/integrity/check_landing_cases.py")
  for (const c of integrityCases) {
    assert.match(probe, new RegExp(`"${c.id}": \\("${c.verdict}", ${c.code ? `"${c.code}"` : "None"}\\)`), c.id)
    if (c.code) assert.ok(checks.find((k) => k.id === c.failAt)?.codes.includes(c.code), `${c.id} stops at the check that owns ${c.code}`)
  }
})

test("the rule settlement is the matcher's recorded exact trio, and the rest are labelled illustrative", () => {
  const rule = integrityCases.find((c) => c.id === "rule")
  const exact = engineCases.find((c) => c.id === "exact")
  assert.ok(rule && exact)
  assert.equal(rule.outcome, "authorized")
  assert.equal(rule.rows[0].amountCents, exact.records[0].amountCents)
  assert.match(rule.source, /Recorded deterministic result/)
  for (const c of integrityCases.filter((x) => x.id !== "rule")) {
    assert.match(c.source, /^Illustrative proposal/)
    assert.equal(c.outcome, "review")
  }
})

test("the overlay positions match the column render's anchors, one block per check, top first", () => {
  const json = JSON.parse(read("frontend/scripts/sculptures/column-anchors.json"))
  assert.deepEqual(columnAnchors, json)
  assert.equal(columnAnchors.blocks.length, checks.length)
  const stops = columnAnchors.blocks.map((b) => b.stop[1])
  assert.ok(columnAnchors.entry[1] < stops[0], "records enter above check 01")
  stops.slice(1).forEach((y, i) => assert.ok(y > stops[i], "each check sits below the one before"))
  assert.ok(columnAnchors.exit[1] > stops[stops.length - 1], "authorized records leave below check 06")
})

test("the moving record shows the case's own invoice reference and amount", () => {
  const byId = Object.fromEntries(integrityCases.map((c) => [c.id, recordOf(c)]))
  assert.deepEqual(byId.rule, { kind: "Matcher", reference: "INV-95724", amountCents: 6800 })
  assert.deepEqual(byId.proposal, { kind: "AI proposal", reference: "INV-64208", amountCents: 201400 })
  assert.deepEqual(byId.twice, { kind: "AI proposal", reference: "INV-95724", amountCents: 6800 })
  assert.deepEqual(byId.ambiguous, { kind: "AI proposal", reference: "INV-78070", amountCents: 287200 })
})
