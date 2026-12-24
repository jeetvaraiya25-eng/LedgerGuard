import assert from "node:assert/strict"
import { test } from "node:test"

import { authFailureMessage, emailError, passwordConfirmationError, passwordError, safeNextPath } from "./validation.ts"

test("password validation matches the 12 character minimum", () => {
  assert.equal(passwordError("short-pass"), "Use at least 12 characters.")
  assert.equal(passwordError("a".repeat(12)), null)
  assert.equal(passwordError("a".repeat(129)), "Use at most 128 characters.")
})

test("safe next paths stay on this site", () => {
  assert.equal(safeNextPath("/account"), "/app")
  assert.equal(safeNextPath("//evil.example"), "/app")
  assert.equal(safeNextPath("https://evil.example"), "/app")
  assert.equal(safeNextPath("/\\evil"), "/app")
  assert.equal(safeNextPath("/app/runs/run-123"), "/app/runs/run-123")
  assert.equal(safeNextPath("/app/reviews"), "/app/reviews")
  for (const path of ["/login", "/auth/callback", "/app/../login", "/app/%2f%2fhost", "/app?next=//host", "/app/settings#token"]) {
    assert.equal(safeNextPath(path), "/app")
  }
  assert.equal(safeNextPath(null), "/app")
})

test("auth errors do not repeat tokens", () => {
  const message = authFailureMessage("Bearer fake-access-token-value", "Try again.")
  assert.equal(message, "Try again.")
  assert.equal(message.includes("fake-access-token-value"), false)
  assert.equal(authFailureMessage("Invalid login credentials", "Try again."), "That email or password is not correct.")
})

test("password confirmation must match", () => {
  assert.equal(passwordConfirmationError("a".repeat(12), "a".repeat(11) + "b"), "Those passwords do not match.")
  assert.equal(passwordConfirmationError("a".repeat(12), "a".repeat(12)), null)
})

test("email validation rejects a blank address", () => {
  assert.equal(emailError("not-an-email"), "Enter a valid email address.")
  assert.equal(emailError("person@example.com"), null)
})
