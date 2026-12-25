import assert from "node:assert/strict"
import { test } from "node:test"

import { approvalInvoiceIds } from "./allocation.ts"

test("approval maps every case record to the single invoice", () => {
  assert.deepEqual(
    approvalInvoiceIds(["demo-bank-200", "demo-ledger-200", "demo-invoice-200"], ["demo-invoice-200"]),
    ["demo-invoice-200", "demo-invoice-200", "demo-invoice-200"],
  )
})

test("approval refuses candidate ids and ambiguous invoice sets", () => {
  assert.equal(approvalInvoiceIds(["bank", "invoice-a", "invoice-b", "ledger"], ["invoice-a", "invoice-b"]), null)
  assert.equal(approvalInvoiceIds(["bank", "ledger"], []), null)
})
