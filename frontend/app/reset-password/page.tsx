"use client"

import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useEffect, useRef, useState } from "react"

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
  const [saved, setSaved] = useState(false)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  const started = useRef(false)
  useEffect(() => {
    if (started.current) return
    started.current = true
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
      if (params.has("error") || params.has("error_code") || window.location.hash.includes("error=")) {
        router.replace("/forgot-password?error=expired")
        return
      }
      if (code && !tokenHash) {
        const { data: exchange, error: exchangeError } = await supabase.auth.exchangeCodeForSession(code)
        if (exchangeError) {
          router.replace(`/forgot-password?error=${confirmationRedirectCode(exchangeError.code, exchangeError.message)}`)
          return
        }
        if (!("redirectType" in exchange) || exchange.redirectType !== "recovery" || !exchange.session) {
          setError("This is not a password recovery link. Request a new one.")
          return
        }
        window.history.replaceState({}, "", "/reset-password")
      } else if (!code && tokenHash && type === "recovery") {
        const { error: verifyError } = await supabase.auth.verifyOtp({
          token_hash: tokenHash,
          type: "recovery",
        })
        if (verifyError) {
          router.replace(`/forgot-password?error=${confirmationRedirectCode(verifyError.code, verifyError.message)}`)
          return
        }
        window.history.replaceState({}, "", "/reset-password")
      } else {
        router.replace("/forgot-password?error=missing")
        return
      }
      const { data } = await supabase.auth.getUser()
      if (!data.user) {
        router.replace("/forgot-password?error=missing")
        return
      }
      setReady(true)
    }
    void establish().catch(() => setError("Could not verify the reset link. Request another link."))
  }, [params, router])

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!ready || pending) return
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
    try {
      const { error: updateError } = await supabase.auth.updateUser({ password })
      if (updateError) {
        setError(updateError.code === "same_password" ? "Choose a different password." : "Could not save your password. Try again or request a new link.")
        return
      }
      setPassword("")
      setConfirmation("")
      setSaved(true)
    } catch {
      setError("Could not save your password. Check your connection and try again.")
    } finally {
      setPending(false)
    }
  }

  if (saved) return (
    <AuthShell title="Password updated" description="Use your new password next time you sign in.">
      <Link className="underline" href="/app">Continue to workspace</Link>
    </AuthShell>
  )

  return (
    <AuthShell
      title="Choose a new password"
      description="Use at least 12 characters for your new password."
    >
      {ready ? (
        <form method="post" noValidate onSubmit={onSubmit} className="space-y-4">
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
      ) : !error ? <LoadingState label="Checking the recovery link" /> : null}
      {error && !ready ? (
        <p role="alert" className="mt-4 text-sm leading-6 text-destructive">
          {error}
        </p>
      ) : null}
      <p className="mt-6 text-sm">
        {error && !ready && <><Link href="/forgot-password">Request another link</Link>{" · "}</>}
        <Link href="/login">Back to sign in</Link>
      </p>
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
