import assert from "node:assert/strict"
import { test } from "node:test"

import { reviewCommentError } from "./labels.ts"
import { formatTimestamp, formatTimestampPrecise, formatCents, formatCount, formatKnownCents, formatPercentRatio } from "./money.ts"

test("formatCents keeps exact cents without floating division", () => {
  assert.equal(formatCents(0), "$0.00")
  assert.equal(formatCents(5), "$0.05")
  assert.equal(formatCents(5000), "$50.00")
  assert.equal(formatCents(10000), "$100.00")
  assert.equal(formatCents(-4000), "-$40.00")
  assert.equal(formatCents("123456789012"), "$1,234,567,890.12")
})

test("unknown outstanding is not formatted as confirmed zero", () => {
  assert.equal(formatKnownCents(0, false), "Not confirmed")
  assert.equal(formatKnownCents(0, true), "$0.00")
})

test("formatCents rejects unsafe numbers and unsupported currency", () => {
  assert.equal(formatCents(Number.MAX_SAFE_INTEGER + 2), "Unavailable")
  assert.equal(formatCents(1.5), "Unavailable")
  assert.equal(formatCents("10.00"), "Unavailable")
  assert.equal(formatCents(5000, "JPY"), "Unavailable")
})

test("supported currencies keep two decimals and Indian grouping", () => {
  assert.equal(formatCents(5000, "EUR"), "€50.00")
  assert.equal(formatCents(5000, "GBP"), "£50.00")
  assert.equal(formatCents(125000050, "INR"), "₹12,50,000.50")
  assert.equal(formatCents(12500000050, "INR"), "₹12,50,00,000.50")
  assert.equal(formatCents(125000050, "USD"), "$1,250,000.50")
  assert.equal(formatCents(5000, "AED"), "د.إ\u200E50.00")
  assert.equal(formatCents(-5000, "AED"), "-د.إ\u200E50.00")
  assert.equal(formatCents(125000050, "AED").replaceAll("\u200E", ""), "د.إ1,250,000.50")
  assert.equal(formatCents(5000, "SGD"), "S$50.00 SGD")
  assert.equal(formatCents(5000, "CAD"), "CA$50.00 CAD")
  assert.equal(formatCents(5000, "AUD"), "A$50.00 AUD")
  assert.equal(formatKnownCents(0, false, "INR"), "Not confirmed")
})

test("review comments must explain the decision", () => {
  assert.equal(reviewCommentError("too short"), "The comment must explain the decision in at least 12 characters.")
  assert.equal(reviewCommentError("Supplier confirmed this partial payment."), null)
})

test("ratios and counts stay honest when the denominator is zero", () => {
  assert.equal(formatPercentRatio(22, 25), "88.0%")
  assert.equal(formatPercentRatio(0, 0), "Unavailable")
  assert.equal(formatCount(null), "Unavailable")
})

test("timestamps use consistent UTC text across midnight", () => {
  assert.equal(formatTimestamp("2026-03-01T00:03:00+05:30"), "28 Feb 2026, 18:33 UTC")
  assert.equal(formatTimestamp("invalid"), "Not recorded")
  assert.equal(formatTimestampPrecise("2026-03-01T00:03:07+05:30"), "28 Feb 2026, 18:33:07 UTC")
})
