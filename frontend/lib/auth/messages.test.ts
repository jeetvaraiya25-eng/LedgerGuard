import assert from "node:assert/strict"
import { test } from "node:test"

import {
  confirmationEmailWasSent,
  confirmationRedirectCode,
  linkFailureMessage,
  rateLimitSeconds,
  resendFeedback,
  signInFeedback,
} from "./messages.ts"

test("a consumed confirmation link has its own message", () => {
  const message = linkFailureMessage("consumed")
  assert.equal(message?.includes("already used"), true)
  assert.equal(linkFailureMessage("not-a-code"), null)
})

test("supabase expired codes map to a consumed link", () => {
  assert.equal(confirmationRedirectCode("otp_expired", null), "consumed")
  assert.equal(confirmationRedirectCode(null, "code verifier not found"), "verifier")
  assert.equal(confirmationRedirectCode(null, "unexpected"), "expired")
})

test("duplicate signup does not count as a sent email", () => {
  assert.equal(confirmationEmailWasSent([]), false)
  assert.equal(confirmationEmailWasSent([{ provider: "email" }]), true)
  assert.equal(confirmationEmailWasSent(undefined), false)
})

test("a rejected session is not described as a blocked cookie", () => {
  assert.equal(linkFailureMessage("verify")?.includes("could not be verified"), true)
  assert.equal(linkFailureMessage("session")?.includes("Allow cookies"), true)
})

test("unconfirmed sign-in offers a resend and does not claim success", () => {
  const feedback = signInFeedback({ code: "email_not_confirmed", message: "Email not confirmed" }, false)
  assert.equal(feedback?.offerResend, true)
  assert.equal(feedback?.message.includes("Confirm your email"), true)
  assert.equal(signInFeedback(null, true), null)
  assert.equal(signInFeedback({ message: "Invalid login credentials" }, false)?.offerResend, false)
})

test("resend failures do not claim that a message was sent", () => {
  const limited = resendFeedback({ message: "For security purposes, you can only request this after 45 seconds." })
  assert.equal(limited.sent, false)
  assert.equal(limited.waitSeconds, 45)
  assert.equal(limited.message.includes("No message was sent"), true)
  const missing = resendFeedback({ message: "User not found" })
  assert.equal(missing.sent, false)
  assert.equal(rateLimitSeconds("too many requests"), 60)
})
