import assert from "node:assert/strict"
import { test } from "node:test"

import { accountRequestError, showEmptyWorkspaces } from "./account-load.ts"

test("a rejected token is sign-in required and an unreachable verifier is a different error", () => {
  assert.deepEqual(accountRequestError(401), {
    message: "Sign in is required.",
    code: "unauthenticated",
  })
  assert.deepEqual(accountRequestError(503), {
    message: "Sign-in could not be verified.",
    code: "auth_unavailable",
  })
  assert.equal(accountRequestError(404), null)
  assert.equal(accountRequestError(200), null)
  assert.equal(accountRequestError(500)?.code, "http_error")
})

test("an empty workspace list is shown only after the account request succeeds", () => {
  assert.equal(showEmptyWorkspaces(false, 0), false)
  assert.equal(showEmptyWorkspaces(true, 0), true)
  assert.equal(showEmptyWorkspaces(true, 2), false)
})
