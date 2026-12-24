import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"

import { engineCases, shortfallGapCents } from "./engine-cases.ts"

type SourceRecord = {
  record_id: string
  reference: string
  counterparty: string
  amount_cents: number
  booked_on: string
}

type LabelCase = {
  scenario_type: string
  disposition: string
  candidate_record_ids: string[]
  unmatched_record_ids: string[]
  groups: { allocations: { record_id: string; invoice_id: string }[] }[]
}

const repoRoot = new URL("../../../", import.meta.url)
const read = (path: string) => readFileSync(new URL(path, repoRoot), "utf8")

function records(name: "bank" | "ledger" | "invoices"): SourceRecord[] {
  return (JSON.parse(read(`eval/datasets/v1/inputs/${name}.json`)) as { records: SourceRecord[] }).records
}

function find(record: (typeof engineCases)[number]["records"][number]): SourceRecord {
  const row = records(record.source).find(
    (candidate) =>
      candidate.reference === record.reference &&
      candidate.counterparty === record.counterparty &&
      candidate.amount_cents === record.amountCents &&
      candidate.booked_on === record.bookedOn,
  )
  assert.ok(row, `${record.source} ${record.reference} is a row in the synthetic v1 dataset`)
  return row
}

test("engine case records are real rows in the synthetic v1 dataset", () => {
  for (const item of engineCases) {
    for (const record of item.records) find(record)
  }
})

test("engine cases carry the labelled scenario types", () => {
  const labels = (JSON.parse(read("eval/datasets/v1/labels/labels.json")) as { cases: LabelCase[] }).cases
  for (const item of engineCases) {
    const ids = new Set(item.records.map((record) => find(record).record_id))
    const label = labels.find((candidate) => {
      const linked = [
        ...candidate.candidate_record_ids,
        ...candidate.unmatched_record_ids,
        ...candidate.groups.flatMap((group) => group.allocations.flatMap((a) => [a.record_id, a.invoice_id])),
      ]
      return linked.some((id) => ids.has(id))
    })
    assert.ok(label, `${item.id} has a labelled scenario`)
    assert.equal(label.scenario_type, item.scenarioType)
  }
})

test("engine outcomes follow the documented matcher rules", () => {
  const doc = read("docs/matching.md")
  assert.match(doc, /`ambiguous` \| A bank and ledger share a reference that matches none of two or more equal invoices\./)
  assert.match(
    doc,
    /`partial_or_amount_discrepancy` \| Cash is less than the invoice[^|]*The engine keeps both hypotheses and allocates nothing\./,
  )
  assert.match(doc, /Escalate a cash-versus-invoice shortfall without choosing partial payment or amount discrepancy\./)
  for (const item of engineCases) {
    assert.equal(item.outcome, item.rule === "exact_trio" ? "authorized" : "review")
  }
  const shortfall = engineCases.find((item) => item.id === "shortfall")
  assert.ok(shortfall)
  const cash = shortfall.records.find((record) => record.source === "bank")
  const invoice = shortfall.records.find((record) => record.source === "invoices")
  assert.equal(shortfallGapCents, (invoice?.amountCents ?? 0) - (cash?.amountCents ?? 0))
})
