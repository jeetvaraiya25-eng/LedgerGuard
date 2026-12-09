"use client"

import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useRef, useState } from "react"

import { AuthShell } from "@/components/auth/auth-shell"
import { PasswordField } from "@/components/auth/password-field"
import { Button } from "@/components/ui/button"
import {
  confirmationEmailWasSent,
  linkFailureMessage,
  rateLimitSeconds,
  resendFeedback,
  signInFeedback,
} from "@/lib/auth/messages"
import { authFailureMessage, emailError, passwordConfirmationError, passwordError, safeNextPath } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"

export function CredentialsForm({ mode }: { mode: "login" | "signup" }) {
  const params = useSearchParams()
  const linkMessage = linkFailureMessage(params.get("error"))
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [error, setError] = useState<string | null>(linkMessage)
  const [info, setInfo] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [offerResend, setOfferResend] = useState(
    linkMessage !== null &&
      params.get("error") !== "cancelled" &&
      params.get("error") !== "provider" &&
      params.get("error") !== "configuration" &&
      params.get("error") !== "session" &&
      params.get("error") !== "verify",
  )
  const [resendWait, setResendWait] = useState(0)
  const resendTimer = useRef<number | null>(null)
  const nextPath = safeNextPath(params.get("next"))
  const configured = createBrowserSupabase() !== null

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const validation =
      emailError(email) ??
      passwordError(password) ??
      (mode === "signup" ? passwordConfirmationError(password, confirmation) : null)
    setError(validation)
    setInfo(null)
    if (validation) {
      return
    }
    const supabase = createBrowserSupabase()
    if (!supabase) {
      setError("Supabase is not configured for this frontend.")
      return
    }
    setPending(true)
    try {
      if (mode === "signup") {
        const { data, error: signUpError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
        })
        if (signUpError) {
          const wait = rateLimitSeconds(signUpError.message)
          setOfferResend(wait === null)
          setError(
            wait !== null
              ? `Wait ${wait} seconds before trying again. No message was sent.`
              : authFailureMessage(signUpError.message, "The account could not be created."),
          )
          return
        }
        const sent = confirmationEmailWasSent(data.user?.identities)
        setOfferResend(true)
        setError(null)
        setInfo(
          sent
            ? "Check your email and open the confirmation link in this browser. The link works once. If it was opened on another device first, request another message below."
            : "No new confirmation message was sent. If this email still needs confirmation, request one below. If it is already confirmed, sign in.",
        )
        setPassword("")
        setConfirmation("")
        return
      }
      await supabase.auth.initialize()
      const { data, error: signInError } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      })
      const feedback = signInFeedback(signInError, Boolean(data.session))
      if (feedback) {
        setError(feedback.message)
        setOfferResend(feedback.offerResend)
        return
      }
      const accessToken = data.session?.access_token
      const refreshToken = data.session?.refresh_token
      if (!accessToken || !refreshToken) {
        setError("Sign-in did not keep a session in this browser. Allow cookies for this site and try again.")
        setOfferResend(false)
        return
      }
      const form = document.createElement("form")
      form.method = "post"
      form.action = "/auth/session"
      for (const [name, value] of [
        ["access_token", accessToken],
        ["refresh_token", refreshToken],
        ["next", nextPath],
      ] as const) {
        const input = document.createElement("input")
        input.type = "hidden"
        input.name = name
        input.value = value
        form.append(input)
      }
      document.body.append(form)
      form.submit()
    } catch {
      setError("The request could not be completed. Try again.")
      setOfferResend(false)
    } finally {
      setPending(false)
    }
  }

  async function resend() {
    const validation = emailError(email)
    setError(validation)
    if (validation) {
      return
    }
    const supabase = createBrowserSupabase()
    if (!supabase) {
      setError("Supabase is not configured for this frontend.")
      return
    }
    setPending(true)
    try {
      const { error: resendError } = await supabase.auth.resend({
        type: "signup",
        email: email.trim(),
        options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
      })
      const feedback = resendFeedback(resendError)
      if (resendTimer.current !== null) {
        window.clearInterval(resendTimer.current)
      }
      const wait = feedback.waitSeconds ?? 0
      setResendWait(wait)
      if (wait > 0) {
        resendTimer.current = window.setInterval(() => {
          setResendWait((current) => {
            if (current <= 1) {
              if (resendTimer.current !== null) {
                window.clearInterval(resendTimer.current)
              }
              return 0
            }
            return current - 1
          })
        }, 1000)
      }
      if (feedback.sent) {
        setError(null)
        setInfo(feedback.message)
      } else {
        setInfo(null)
        setError(feedback.message)
      }
    } catch {
      setInfo(null)
      setError("The confirmation email could not be sent.")
    } finally {
      setPending(false)
    }
  }

  async function signInWith(provider: "google" | "github") {
    const supabase = createBrowserSupabase()
    if (!supabase) {
      setError("Supabase is not configured for this frontend.")
      return
    }
    setPending(true)
    setError(null)
    const { error: oauthError } = await supabase.auth.signInWithOAuth({
      provider,
      options: {
        redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(nextPath)}`,
      },
    })
    if (oauthError) {
      setPending(false)
      setError(authFailureMessage(oauthError.message, "The provider sign-in could not start."))
    }
  }

  return (
    <AuthShell
      title={mode === "login" ? "Sign in" : "Create an account"}
      description={
        mode === "login"
          ? "Use the email and password for your LedgerGuard account, or continue with Google or GitHub."
          : "Use at least 12 characters and confirm the password. Open the confirmation link in this browser. A link opened on another device works only once and cannot reach localhost."
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <label className="block text-sm font-medium" htmlFor="email">
          Email
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="mt-1 h-11 w-full rounded-md border border-input bg-background px-3 text-base"
          />
        </label>
        <PasswordField
          id="password"
          label="Password"
          value={password}
          onChange={setPassword}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
        />
        {mode === "signup" ? (
          <PasswordField
            id="confirm-password"
            label="Confirm password"
            value={confirmation}
            onChange={setConfirmation}
            autoComplete="new-password"
          />
        ) : null}
        {error ? (
          <p role="alert" className="text-sm leading-6 text-destructive">
            {error}
          </p>
        ) : null}
        {info ? <p className="text-sm leading-6 text-muted-foreground">{info}</p> : null}
        <Button type="submit" className="h-11 w-full" disabled={pending || !configured}>
          {pending ? "Working…" : mode === "login" ? "Sign in" : "Create account"}
        </Button>
      </form>
      {offerResend ? (
        <div className="mt-4">
          <Button type="button" variant="outline" className="h-11 w-full" disabled={pending || resendWait > 0 || !configured} onClick={resend}>
            {resendWait > 0 ? `Wait ${resendWait} seconds` : "Resend confirmation email"}
          </Button>
        </div>
      ) : null}
      <div className="mt-4 grid gap-2">
        <Button type="button" variant="outline" className="h-11" disabled={pending || !configured} onClick={() => signInWith("google")}>
          Continue with Google
        </Button>
        <Button type="button" variant="outline" className="h-11" disabled={pending || !configured} onClick={() => signInWith("github")}>
          Continue with GitHub
        </Button>
      </div>
      <p className="mt-6 text-sm leading-6 text-muted-foreground">
        {mode === "login" ? (
          <>
            <Link className="underline-offset-4 hover:underline" href="/forgot-password">
              Forgot password
            </Link>
            {" · "}
            <Link className="underline-offset-4 hover:underline" href="/signup">
              Create an account
            </Link>
          </>
        ) : (
          <Link className="underline-offset-4 hover:underline" href="/login">
            Already confirmed? Sign in
          </Link>
        )}
      </p>
    </AuthShell>
  )
}
