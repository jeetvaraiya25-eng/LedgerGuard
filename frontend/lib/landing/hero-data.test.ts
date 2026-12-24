import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { recordedRun, sampleTrios, v1Sample } from "./hero-data.ts"

type SourceRecord = {
  reference: string
  counterparty: string
  amount_cents: number
  booked_on: string
  currency: string
}

const repoRoot = new URL("../../../", import.meta.url)

function records(name: "bank" | "ledger" | "invoices"): SourceRecord[] {
  const file = new URL(`eval/datasets/v1/inputs/${name}.json`, repoRoot)
  return (JSON.parse(readFileSync(file, "utf8")) as { records: SourceRecord[] }).records
}

test("hero sample figures match the committed synthetic v1 dataset", () => {
  const bank = records("bank")
  const ledger = records("ledger")
  const invoices = records("invoices")
  assert.equal(bank.length, v1Sample.bankRows)
  assert.equal(ledger.length, v1Sample.ledgerLines)
  assert.equal(invoices.length, v1Sample.invoices)
  assert.equal(
    invoices.reduce((sum, row) => sum + row.amount_cents, 0),
    v1Sample.invoiceGrossCents,
  )
  const dates = [...bank, ...ledger, ...invoices].map((row) => row.booked_on).sort()
  assert.equal(dates[0], v1Sample.firstBookedOn)
  assert.equal(dates.at(-1), v1Sample.lastBookedOn)
  for (const row of [...bank, ...ledger, ...invoices]) {
    assert.equal(row.currency, "USD")
  }
})

test("hero sample trios are real rows in all three sources", () => {
  for (const trio of sampleTrios) {
    for (const source of ["bank", "ledger", "invoices"] as const) {
      const match = records(source).find(
        (row) =>
          row.reference === trio.reference &&
          row.counterparty === trio.counterparty &&
          row.amount_cents === trio.amounts[source] &&
          row.booked_on === trio.bookedOn,
      )
      assert.ok(match, `${trio.reference} ${source} row is in the v1 sample`)
    }
  }
})

test("hero decision counts match the recorded deterministic run", () => {
  const doc = readFileSync(new URL("docs/matching.md", repoRoot), "utf8")
  assert.match(doc, new RegExp(`Auto-resolved decisions: ${recordedRun.autoResolved}\\.`))
  assert.match(doc, new RegExp(`Escalated decisions: ${recordedRun.escalated}\\.`))
  const { scenarioAccuracy: s, allocationPrecision: p, allocationRecall: r } = recordedRun
  assert.match(doc, new RegExp(`Scenario accuracy \\| ${s.correct}/${s.total} \\|`))
  assert.match(doc, new RegExp(`Allocation precision \\| ${p.correct}/${p.total} \\|`))
  assert.match(doc, new RegExp(`Allocation recall \\| ${r.correct}/${r.total} \\|`))
})
