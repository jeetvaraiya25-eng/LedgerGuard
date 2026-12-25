"use client"

import { ProviderMark } from "./provider-mark"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useEffect, useRef, useState } from "react"

import { useFormReady } from "@/components/auth/use-form-ready"
import { AuthShell } from "@/components/auth/auth-shell"
import { PasswordField } from "@/components/auth/password-field"
import { Button } from "@/components/ui/button"
import {
  accountStatusHidden,
  confirmationNotice,
  linkFailureMessage,
  rateLimitSeconds,
  resendFeedback,
  signInFeedback,
} from "@/lib/auth/messages"
import { authFailureMessage, emailError, passwordConfirmationError, passwordError, safeNextPath } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"

export function CredentialsForm({ mode }: { mode: "login" | "signup" }) {
  const interactive = useFormReady()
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

  useEffect(() => () => {
    if (resendTimer.current !== null) window.clearInterval(resendTimer.current)
  }, [])

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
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
    let navigating = false
    setPending(true)
    try {
      if (mode === "signup") {
        const { data: signup, error: signUpError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
        })
        if (signUpError && !accountStatusHidden(signUpError)) {
          const wait = rateLimitSeconds(signUpError.message)
          setOfferResend(wait === null)
          setError(
            wait !== null
              ? `Wait ${wait} seconds before trying again. No message was sent.`
              : authFailureMessage(signUpError.message, "The account could not be created."),
          )
          return
        }
        // When email confirmation is off in Supabase, sign-up returns a session: sign straight in.
        if (!signUpError && signup?.session?.access_token && signup.session.refresh_token) {
          startSession(signup.session.access_token, signup.session.refresh_token, "/app")
          navigating = true
          return
        }
        setOfferResend(true)
        setError(null)
        setInfo(confirmationNotice)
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
      startSession(accessToken, refreshToken, nextPath)
      navigating = true
    } catch {
      setError("The request could not be completed. Try again.")
      setOfferResend(false)
    } finally {
      if (!navigating) setPending(false)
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
    try {
      const { error: oauthError } = await supabase.auth.signInWithOAuth({
        provider,
        options: {
          redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(nextPath)}`,
        },
      })
      if (!oauthError) return
    } catch {
      // Keep provider payloads out of the UI.
    }
    setPending(false)
    setError("Provider sign-in could not start. Try again in a regular browser window.")
  }

  return (
    <AuthShell
      title={mode === "login" ? "Sign in" : "Create an account"}
      description={
        mode === "login"
          ? "Welcome back to your workspace."
          : "Use at least 12 characters. Open the confirmation email in this browser."
      }
    >
      <form method="post" inert={!interactive} onSubmit={onSubmit} className="space-y-4" noValidate>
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
        {info ? <p role="status" className="text-sm leading-6 text-muted-foreground">{info}</p> : null}
        <Button type="submit" className="h-11 w-full" disabled={!interactive || pending || !configured}>
          {pending ? "Working…" : mode === "login" ? "Sign in" : "Create account"}
        </Button>
      </form>
      {offerResend ? (
        <div className="mt-4">
          <Button type="button" variant="outline" className="h-11 w-full" disabled={!interactive || pending || resendWait > 0 || !configured} onClick={resend}>
            {resendWait > 0 ? `Wait ${resendWait} seconds` : "Resend confirmation email"}
          </Button>
        </div>
      ) : null}
      <div data-divider="">or</div>
      <div className="mt-4 grid gap-2">
        <Button type="button" variant="outline" className="h-11" disabled={!interactive || pending || !configured} onClick={() => signInWith("google")}>
          <ProviderMark provider="google" /> Continue with Google
        </Button>
        <Button type="button" variant="outline" className="h-11" disabled={!interactive || pending || !configured} onClick={() => signInWith("github")}>
          <ProviderMark provider="github" /> Continue with GitHub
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

// Hands the tokens to the server route that sets the session cookies, then opens the workspace.
function startSession(accessToken: string, refreshToken: string, next: string) {
  const form = document.createElement("form")
  form.method = "post"
  form.action = "/auth/session"
  for (const [name, value] of [
    ["access_token", accessToken],
    ["refresh_token", refreshToken],
    ["next", next],
  ] as const) {
    const input = document.createElement("input")
    input.type = "hidden"
    input.name = name
    input.value = value
    form.append(input)
  }
  document.body.append(form)
  form.submit()
}
