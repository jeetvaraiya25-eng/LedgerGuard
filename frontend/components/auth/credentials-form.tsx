"use client"

import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { useState } from "react"

import { AuthShell } from "@/components/auth/auth-shell"
import { Button } from "@/components/ui/button"
import { authFailureMessage, emailError, passwordError, safeNextPath } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"

const notices: Record<string, string> = {
  cancelled: "The provider sign-in was cancelled.",
  provider: "The provider could not complete sign-in.",
  expired: "That link is invalid or has expired. Request a new one.",
  missing: "The sign-in link was incomplete. Try again.",
  configuration: "Supabase is not configured for this frontend.",
  confirmed: "Email confirmed. Sign in to continue.",
}

export function CredentialsForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter()
  const params = useSearchParams()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState<string | null>(notices[params.get("error") ?? ""] ?? null)
  const [info, setInfo] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const nextPath = safeNextPath(params.get("next"))
  const configured = createBrowserSupabase() !== null

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(emailError(email) ?? passwordError(password))
    if (emailError(email) || passwordError(password)) {
      return
    }
    const supabase = createBrowserSupabase()
    if (!supabase) {
      setError("Supabase is not configured for this frontend.")
      return
    }
    setPending(true)
    setInfo(null)
    try {
      if (mode === "signup") {
        const { error: signUpError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
        })
        if (signUpError) {
          setError(authFailureMessage(signUpError.message, "The account could not be created."))
          return
        }
        setInfo("Check your email and open the confirmation link before signing in.")
        setPassword("")
        return
      }
      const { error: signInError } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      })
      if (signInError) {
        setError(authFailureMessage(signInError.message, "Sign-in could not be completed."))
        return
      }
      router.replace(nextPath)
      router.refresh()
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
          : "Password confirmation is required. Use at least 12 characters. A confirmation email is sent before the account can sign in."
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
        <label className="block text-sm font-medium" htmlFor="password">
          Password
          <input
            id="password"
            name="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            required
            minLength={12}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="mt-1 h-11 w-full rounded-md border border-input bg-background px-3 text-base"
          />
        </label>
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
