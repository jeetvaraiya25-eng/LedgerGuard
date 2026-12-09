"use client"

import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Suspense, useState } from "react"

import { AuthShell } from "@/components/auth/auth-shell"
import { Button } from "@/components/ui/button"
import { LoadingState } from "@/components/shared/loading-state"
import { linkFailureMessage, rateLimitSeconds } from "@/lib/auth/messages"
import { emailError } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"

function ForgotPasswordForm() {
  const params = useSearchParams()
  const [email, setEmail] = useState("")
  const [error, setError] = useState<string | null>(linkFailureMessage(params.get("error")))
  const [info, setInfo] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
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
      const { error: resetError } = await supabase.auth.resetPasswordForEmail(email.trim(), {
        redirectTo: `${window.location.origin}/reset-password`,
      })
      if (resetError) {
        const wait = rateLimitSeconds(resetError.message)
        setInfo(null)
        setError(
          wait !== null
            ? `Wait ${wait} seconds before requesting another recovery email. No message was sent.`
            : "The recovery email could not be sent.",
        )
        return
      }
      setInfo("If an account exists for that email, a recovery message has been sent.")
      setError(null)
    } catch {
      setInfo(null)
      setError("The recovery email could not be sent.")
    } finally {
      setPending(false)
    }
  }

  return (
    <AuthShell
      title="Reset your password"
      description="Enter the account email. The recovery link opens a page where you can choose a new password of at least 12 characters."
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
        {error ? (
          <p role="alert" className="text-sm leading-6 text-destructive">
            {error}
          </p>
        ) : null}
        {info ? <p className="text-sm leading-6 text-muted-foreground">{info}</p> : null}
        <Button type="submit" className="h-11 w-full" disabled={pending}>
          {pending ? "Sending…" : "Send recovery email"}
        </Button>
      </form>
      <p className="mt-6 text-sm">
        <Link className="underline-offset-4 hover:underline" href="/login">
          Back to sign in
        </Link>
      </p>
    </AuthShell>
  )
}

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading recovery" />}>
      <ForgotPasswordForm />
    </Suspense>
  )
}
