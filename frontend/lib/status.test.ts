import assert from "node:assert/strict"
import { test } from "node:test"

import { statusPresentation, statusTones } from "./status.ts"

test("every status has a text label and is not color-only", () => {
  for (const tone of statusTones) {
    const presentation = statusPresentation[tone]
    assert.ok(presentation.label.length > 0)
    assert.notEqual(presentation.className, "")
  }
  const labels = statusTones.map((tone) => statusPresentation[tone].label)
  assert.equal(new Set(labels).size, labels.length)
})
