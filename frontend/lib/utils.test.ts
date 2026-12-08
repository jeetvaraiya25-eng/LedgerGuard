import assert from "node:assert/strict"
import { test } from "node:test"

import { cn } from "./utils.ts"

test("cn merges tailwind classes and keeps the later utility", () => {
  assert.equal(cn("px-2", "px-4", false && "hidden"), "px-4")
})
