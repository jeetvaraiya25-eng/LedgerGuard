import assert from "node:assert/strict"
import { test } from "node:test"

import { currencyFromProfile, currencyLabel, currencyOptions, normalizeCurrency, SUPPORTED_CURRENCIES } from "./currency.ts"

test("the currency registry lists the eight supported codes", () => {
  assert.deepEqual(SUPPORTED_CURRENCIES.map((item) => item.code), ["USD", "INR", "EUR", "GBP", "AED", "SGD", "CAD", "AUD"])
  assert.equal(normalizeCurrency("inr"), "INR")
  assert.equal(normalizeCurrency("JPY"), null)
  assert.equal(currencyOptions().length, 8)
  assert.match(currencyLabel("INR"), /Indian Rupee INR/)
})

test("a profile reload keeps an unsaved currency choice", () => {
  assert.equal(currencyFromProfile("INR", "EUR", true), "EUR")
  assert.equal(currencyFromProfile("INR", "EUR", false), "INR")
  assert.equal(currencyFromProfile(null, "USD", false), "USD")
  assert.equal(currencyFromProfile("JPY", "GBP", true), "GBP")
})
