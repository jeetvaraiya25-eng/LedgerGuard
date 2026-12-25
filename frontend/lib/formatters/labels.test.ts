import assert from "node:assert/strict"
import test from "node:test"

import { sentenceLabel, verdictLabel } from "./labels.ts"

test("every verdict the backend can return has a readable label", () => {
  const expected: Record<string, string> = {
    SUPPORTED: "Supported",
    UNSUPPORTED: "Not supported",
    INSUFFICIENT_EVIDENCE: "Insufficient evidence",
    CONFLICTING_EVIDENCE: "Conflicting evidence",
    INVALID_PROPOSAL: "Invalid proposal",
    PASS: "Passed",
    FAIL: "Failed",
  }
  for (const [code, label] of Object.entries(expected)) assert.equal(verdictLabel(code), label)
})

test("unknown codes become sentence case instead of raw enums", () => {
  assert.equal(verdictLabel("SOMETHING_NEW"), "Something new")
  assert.equal(sentenceLabel("partial_or_amount_discrepancy"), "Partial or amount discrepancy")
  assert.equal(sentenceLabel("partial or amount discrepancy"), "Partial or amount discrepancy")
})
