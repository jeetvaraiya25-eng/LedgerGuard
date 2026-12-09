"use client"

import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

import { AuthShell } from "@/components/auth/auth-shell"
import { Button } from "@/components/ui/button"
import { LoadingState } from "@/components/shared/loading-state"
import { PasswordField } from "@/components/auth/password-field"
import { confirmationRedirectCode } from "@/lib/auth/messages"
import { passwordConfirmationError, passwordError } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"

function ResetPasswordForm() {
  const router = useRouter()
  const params = useSearchParams()
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  useEffect(() => {
    const supabase = createBrowserSupabase()
    const code = params.get("code")
    const tokenHash = params.get("token_hash")
    const type = params.get("type")
    async function establish() {
      await Promise.resolve()
      if (!supabase) {
        setError("Supabase is not configured for this frontend.")
        return
      }
      if (code) {
        const { error: exchangeError } = await supabase.auth.exchangeCodeForSession(code)
        if (exchangeError) {
          router.replace(`/forgot-password?error=${confirmationRedirectCode(exchangeError.code, exchangeError.message)}`)
          return
        }
        window.history.replaceState({}, "", "/reset-password")
      } else if (tokenHash && type) {
        const { error: verifyError } = await supabase.auth.verifyOtp({
          token_hash: tokenHash,
          type: type === "recovery" ? "recovery" : "email",
        })
        if (verifyError) {
          router.replace(`/forgot-password?error=${confirmationRedirectCode(verifyError.code, verifyError.message)}`)
          return
        }
        window.history.replaceState({}, "", "/reset-password")
      }
      const { data } = await supabase.auth.getUser()
      if (!data.user) {
        router.replace("/forgot-password?error=missing")
        return
      }
      setReady(true)
    }
    void establish()
  }, [params, router])

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const validation = passwordError(password) ?? passwordConfirmationError(password, confirmation)
    setError(validation)
    if (validation) {
      return
    }
    const supabase = createBrowserSupabase()
    if (!supabase) {
      return
    }
    setPending(true)
    const { error: updateError } = await supabase.auth.updateUser({ password })
    setPending(false)
    if (updateError) {
      setError("The password could not be changed. Request a new recovery email.")
      return
    }
    router.replace("/account")
    router.refresh()
  }

  return (
    <AuthShell
      title="Choose a new password"
      description="Use at least 12 characters. This replaces the password for the account that opened the recovery link."
    >
      {ready ? (
        <form onSubmit={onSubmit} className="space-y-4">
          <PasswordField id="new-password" label="New password" value={password} onChange={setPassword} autoComplete="new-password" />
          <PasswordField
            id="confirm-password"
            label="Confirm password"
            value={confirmation}
            onChange={setConfirmation}
            autoComplete="new-password"
          />
          {error ? (
            <p role="alert" className="text-sm leading-6 text-destructive">
              {error}
            </p>
          ) : null}
          <Button type="submit" className="h-11 w-full" disabled={pending}>
            {pending ? "Saving…" : "Save password"}
          </Button>
        </form>
      ) : (
        <LoadingState label={error ? "Recovery link" : "Checking the recovery link"} />
      )}
      {error && !ready ? (
        <p role="alert" className="mt-4 text-sm leading-6 text-destructive">
          {error}
        </p>
      ) : null}
    </AuthShell>
  )
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<LoadingState label="Checking the recovery link" />}>
      <ResetPasswordForm />
    </Suspense>
  )
}
