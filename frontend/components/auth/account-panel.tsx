"use client"

import { DashboardSkeleton } from "@/components/layout/dashboard-skeleton"

import { useRouter } from "next/navigation"
import { useEffect, useRef, useState } from "react"

import { Layers, Fingerprint, UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api/client"
import { accountRequestError, showEmptyWorkspaces } from "@/lib/auth/account-load"
import { PasswordField } from "@/components/auth/password-field"
import { resendFeedback } from "@/lib/auth/messages"
import { passwordConfirmationError, passwordError } from "@/lib/auth/validation"
import { createBrowserSupabase } from "@/lib/supabase/browser"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DashboardSelect } from "@/components/shared/dashboard-select"
import { currencyFromProfile, currencyOptions, DEFAULT_CURRENCY, normalizeCurrency } from "@/lib/currency"

type Profile = { id: string; display_name: string | null; default_currency?: string | null }
type Workspace = { id: string; name: string; owner_id: string; currency?: string }

async function accountRequest(path: string, accessToken: string, method: "GET" | "POST" | "PUT" = "GET", body?: unknown) {
  const { resolveApiBaseUrl } = await import("@/lib/api/client")
  const response = await fetch(`${resolveApiBaseUrl()}${path}`, {
    method,
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  })
  const failure = accountRequestError(response.status)
  if (failure) {
    throw new ApiError(failure.message, response.status, failure.code)
  }
  return response
}

export function AccountPanel({ onWorkspaceCreated, onboarding = false }: { onWorkspaceCreated?: () => void; onboarding?: boolean }) {
  const router = useRouter()
  const workspace = useWorkspace()
  const [email, setEmail] = useState<string | null>(null)
  const [confirmed, setConfirmed] = useState(true)
  const [hasEmailIdentity, setHasEmailIdentity] = useState(false)
  const [profileName, setProfileName] = useState("")
  const [defaultCurrency, setDefaultCurrency] = useState(DEFAULT_CURRENCY)
  const [workspaceCurrency, setWorkspaceCurrency] = useState(DEFAULT_CURRENCY)
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspaceName, setWorkspaceName] = useState("")
  const [currencyMessage, setCurrencyMessage] = useState<string | null>(null)
  const [currentPassword, setCurrentPassword] = useState("")
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [accountLoaded, setAccountLoaded] = useState(false)
  const [created, setCreated] = useState(false)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const tokenRef = useRef(workspace.token)
  const workspacesRef = useRef(workspace.workspaces)
  const selectedCurrencyRef = useRef(DEFAULT_CURRENCY)
  const savedCurrencyRef = useRef(DEFAULT_CURRENCY)
  const currencyDirtyRef = useRef(false)
  const workspaceCurrencyRef = useRef(DEFAULT_CURRENCY)
  const workspaceCurrencyDirtyRef = useRef(false)
  const loadGenerationRef = useRef(0)

  useEffect(() => {
    tokenRef.current = workspace.token
    workspacesRef.current = workspace.workspaces
  }, [workspace.token, workspace.workspaces])

  function chooseDefaultCurrency(code: string) {
    const next = normalizeCurrency(code) ?? DEFAULT_CURRENCY
    selectedCurrencyRef.current = next
    currencyDirtyRef.current = next !== savedCurrencyRef.current
    setDefaultCurrency(next)
    setCurrencyMessage(null)
  }

  function chooseWorkspaceCurrency(code: string) {
    const next = normalizeCurrency(code) ?? DEFAULT_CURRENCY
    workspaceCurrencyRef.current = next
    workspaceCurrencyDirtyRef.current = true
    setWorkspaceCurrency(next)
  }

  useEffect(() => {
    let active = true
    const generation = ++loadGenerationRef.current
    const supabase = createBrowserSupabase()
    void (async () => {
      await Promise.resolve()
      if (!active || generation !== loadGenerationRef.current) return
      if (workspace.status === "loading") return
      if (!supabase) {
        setError("Supabase is not configured for this frontend.")
        setLoading(false)
        return
      }
      const accessToken = tokenRef.current
      const owner = workspace.owner
      if (workspace.status === "unconfigured" || workspace.status === "error" || !accessToken || !owner) {
        if (workspace.status === "error" && workspace.error === "Sign-in did not keep a session in this browser.") {
          router.replace("/login?next=/account")
          return
        }
        setError(workspace.error ?? "Sign-in did not keep a session in this browser. Allow cookies for this site and try again.")
        setLoading(false)
        return
      }
      setEmail(workspace.email)
      try {
        const [{ data: sessionData }, profileResponse] = await Promise.all([
          supabase.auth.getSession(),
          accountRequest("/me", accessToken),
        ])
        if (!active || generation !== loadGenerationRef.current) return
        const user = sessionData.session?.user
        if (!user || user.id !== owner) {
          setError("Could not verify your session. Please sign in again.")
          setLoading(false)
          return
        }
        setConfirmed(Boolean(user.email_confirmed_at))
        setHasEmailIdentity((user.identities ?? []).some((identity) => identity.provider === "email"))
        const profileBody = profileResponse.status === 404
          ? await (await accountRequest("/me", accessToken, "PUT", {})).json()
          : await profileResponse.json()
        if (!active || generation !== loadGenerationRef.current) return
        const profile = profileBody as Profile
        if (profile.id !== owner) {
          setError("The profile does not belong to the signed-in account.")
          return
        }
        setProfileName(profile.display_name ?? "")
        const savedCurrency = normalizeCurrency(profile.default_currency) ?? DEFAULT_CURRENCY
        savedCurrencyRef.current = savedCurrency
        const nextCurrency = currencyFromProfile(savedCurrency, selectedCurrencyRef.current, currencyDirtyRef.current)
        selectedCurrencyRef.current = nextCurrency
        setDefaultCurrency(nextCurrency)
        if (!workspaceCurrencyDirtyRef.current) {
          workspaceCurrencyRef.current = savedCurrency
          setWorkspaceCurrency(savedCurrency)
        }
        const workspaceBody = workspacesRef.current.map((item) => ({ id: item.id, name: item.name, owner_id: owner, currency: item.currency ?? "USD" }))
        if (onboarding && workspaceBody.length) { window.location.reload(); return }
        setWorkspaces(workspaceBody)
        setAccountLoaded(true)
      } catch (caught) {
        setError(caught instanceof ApiError ? caught.message : "The account could not be loaded.")
      } finally {
        if (active && generation === loadGenerationRef.current) setLoading(false)
      }
    })().catch(() => { setLoading(false); setError("Could not load your account. Refresh and try again.") })
    return () => { active = false }
  }, [router, onboarding, workspace.status, workspace.owner, workspace.email, workspace.error])

  async function perform(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setMessage(null)
    setError(null)
    try {
      await action()
    } catch {
      setError("The request failed. Check your connection and try again.")
    } finally {
      setBusy(false)
    }
  }

  async function accessToken() {
    const supabase = createBrowserSupabase()
    if (!supabase) {
      return null
    }
    const { data: userData, error: userError } = await supabase.auth.getUser()
    if (userError || !userData.user) {
      router.replace("/login?next=/account")
      return null
    }
    const { data } = await supabase.auth.getSession()
    if (!data.session?.access_token) {
      setError("Sign-in did not keep a session in this browser. Allow cookies for this site and try again.")
      return null
    }
    return data.session.access_token
  }

  async function saveProfile() {
    setError(null)
    const token = await accessToken()
    if (!token) {
      return
    }
    const response = await accountRequest("/me", token, "PUT", { display_name: profileName })
    if (!response.ok) {
      setError("The profile could not be saved.")
      return
    }
    setMessage("Profile saved.")
  }

  async function saveCurrency() {
    setError(null)
    setCurrencyMessage(null)
    const token = await accessToken()
    if (!token) {
      return
    }
    const requested = selectedCurrencyRef.current
    const response = await accountRequest("/me", token, "PUT", { default_currency: requested })
    if (!response.ok) {
      setError("The currency preference could not be saved.")
      setCurrencyMessage(null)
      return
    }
    const saved = (await response.json()) as Profile
    const code = normalizeCurrency(saved.default_currency) ?? requested
    loadGenerationRef.current += 1
    savedCurrencyRef.current = code
    selectedCurrencyRef.current = code
    currencyDirtyRef.current = false
    setDefaultCurrency(code)
    if (!workspaceCurrencyDirtyRef.current) {
      workspaceCurrencyRef.current = code
      setWorkspaceCurrency(code)
    }
    const current = workspace.workspaceCurrency
    setCurrencyMessage(
      current && workspace.workspaceName && current !== code
        ? `Saved. New workspaces will use ${code}. ${workspace.workspaceName} stays in ${current} because its amounts are recorded in ${current}. Create a ${code} workspace below to work in ${code}.`
        : `Saved. New workspaces will use ${code}.`,
    )
  }

  async function addWorkspace() {
    setError(null)
    const name = workspaceName.trim()
    if (!name) {
      setError("Enter a workspace name.")
      return
    }
    const token = await accessToken()
    if (!token) {
      return
    }
    const response = await accountRequest("/workspaces", token, "POST", { name, currency: workspaceCurrencyRef.current })
    if (response.status === 409) {
      setError("A workspace with that name already exists.")
      return
    }
    if (!response.ok) {
      setError("The workspace could not be created.")
      return
    }
    const created = (await response.json()) as Workspace
    setWorkspaces((current) => [...current, created])
    if (onboarding) setCreated(true)
    setWorkspaceName("")
    onWorkspaceCreated?.()
  }

  async function changePassword() {
    const validation = passwordError(currentPassword) ?? passwordError(password) ?? passwordConfirmationError(password, confirmation)
    setError(validation)
    setMessage(null)
    if (validation || !email) {
      if (!email) {
        setError("This account has no email address for a password change.")
      }
      return
    }
    const supabase = createBrowserSupabase()
    const { error: currentError } = await supabase!.auth.signInWithPassword({
      email,
      password: currentPassword,
    })
    if (currentError) {
      setError("The current password is not correct.")
      return
    }
    const { error: updateError } = await supabase!.auth.updateUser({ password })
    if (updateError) {
      setError("The password could not be changed.")
      return
    }
    setCurrentPassword("")
    setPassword("")
    setConfirmation("")
    setMessage("Password changed.")
  }

  async function resend() {
    const supabase = createBrowserSupabase()
    if (!email) {
      return
    }
    const { error: resendError } = await supabase!.auth.resend({
      type: "signup",
      email,
      options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
    })
    const feedback = resendFeedback(resendError)
    setError(feedback.sent ? null : feedback.message)
    setMessage(feedback.sent ? feedback.message : null)
  }

  async function logout() {
    const supabase = createBrowserSupabase()
    if (!supabase || (await supabase.auth.signOut()).error) {
      setError("Sign out failed. Check your connection and retry.")
      return
    }
    router.replace("/login")
    router.refresh()
  }

  if (loading) {
    return <DashboardSkeleton compact={onboarding} />
  }

  const workspaceForm = (
        <form onSubmit={event => { event.preventDefault(); void perform(addWorkspace) }} className="flex flex-col gap-3">
          <label className={onboarding ? "text-sm font-medium" : "sr-only"} htmlFor="workspace-name">
            Workspace name
          </label>
          <div className="flex flex-col gap-3 sm:flex-row">
          <input
            id="workspace-name"
            value={workspaceName}
            onChange={(event) => setWorkspaceName(event.target.value)}
            maxLength={120}
            placeholder={onboarding ? "Company or team name" : "Workspace name"}
            className="h-11 flex-none sm:flex-1 rounded-md border border-input bg-background px-3 text-base"
          />
          <Button type="submit" disabled={busy || created}>{created ? "Workspace created" : busy ? "Working…" : "Create workspace"}</Button>
          </div>
          <label className="block text-sm font-medium" htmlFor="workspace-currency">Currency for the new workspace</label>
          <DashboardSelect id="workspace-currency" className="w-full max-w-md" currency value={workspaceCurrency} options={currencyOptions()} disabled={busy || created} onChange={chooseWorkspaceCurrency} />
          <p className="text-sm leading-6 text-muted-foreground">This currency stays with the workspace. Financial records are not converted.</p>
        </form>
  )

  if (onboarding) return (
    <section className="workspace-setup">
      <Layers aria-hidden="true" className="setup-mark" />
      <h1>Create your workspace</h1>
      <p className="text-sm text-muted-foreground">Use your company or team name.</p>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {accountLoaded ? workspaceForm : <Button onClick={() => window.location.reload()}>Try again</Button>}
    </section>
  )

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-base">{email}</p>
        <Button type="button" variant="outline" disabled={busy} onClick={() => void perform(logout)}>
          Log out
        </Button>
      </div>
      {!confirmed ? (
        <div className="rounded-md border border-border p-4">
          <p className="text-sm leading-6">Email confirmation is still pending.</p>
          <Button type="button" className="mt-3" variant="outline" disabled={busy} onClick={() => void perform(resend)}>
            Resend confirmation email
          </Button>
        </div>
      ) : null}
      {error ? (
        <p role="alert" className="text-sm leading-6 text-destructive">
          {error}
        </p>
      ) : null}
      {message ? <p className="text-sm leading-6 text-muted-foreground">{message}</p> : null}
      <form onSubmit={event => { event.preventDefault(); void perform(saveProfile) }} className="space-y-3">
        <h2><UserRound aria-hidden="true" />Profile</h2>
        <label className="block text-sm font-medium" htmlFor="display-name">
          Display name
          <input
            id="display-name"
            value={profileName}
            onChange={(event) => setProfileName(event.target.value)}
            maxLength={120}
            className="mt-1 h-11 w-full rounded-md border border-input bg-background px-3 text-base"
          />
        </label>
        <Button type="submit" disabled={busy}>Save profile</Button>
      </form>
      <form onSubmit={event => { event.preventDefault(); void perform(saveCurrency) }} className="space-y-3">
        <h2 className="text-lg font-semibold">Currency</h2>
        <p className="text-sm leading-6 text-muted-foreground">
          Your default currency applies to new workspaces. Existing financial records are not converted or modified.
        </p>
        <label className="block text-sm font-medium" htmlFor="default-currency">Default currency</label>
        <DashboardSelect id="default-currency" className="w-full max-w-md" currency value={defaultCurrency} options={currencyOptions()} disabled={busy} onChange={chooseDefaultCurrency} />
        <Button type="submit" disabled={busy}>Save currency</Button>
        {currencyMessage ? <p className="text-sm leading-6 text-muted-foreground">{currencyMessage}</p> : null}
      </form>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold"><Layers aria-hidden="true" />Workspaces</h2>
        {showEmptyWorkspaces(accountLoaded, workspaces.length) ? (
          <p className="text-sm text-muted-foreground">No workspaces yet.</p>
        ) : null}
        <ul className="space-y-2">
          {workspaces.map((workspace) => (
            <li key={workspace.id} className="rounded-md border border-border px-3 py-2 text-sm">
              {workspace.name} · {workspace.currency ?? "USD"}
            </li>
          ))}
        </ul>
        {workspaceForm}
      </section>
      {hasEmailIdentity ? (
        <form onSubmit={event => { event.preventDefault(); void perform(changePassword) }} className="space-y-3">
          <h2 className="text-lg font-semibold"><Fingerprint aria-hidden="true" />Change password</h2>
          <PasswordField
            id="current-password"
            label="Current password"
            value={currentPassword}
            onChange={setCurrentPassword}
            autoComplete="current-password"
          />
          <PasswordField id="new-password" label="New password" value={password} onChange={setPassword} autoComplete="new-password" />
          <PasswordField
            id="confirm-password"
            label="Confirm password"
            value={confirmation}
            onChange={setConfirmation}
            autoComplete="new-password"
          />
          <Button type="submit" disabled={busy}>Change password</Button>
        </form>
      ) : (
        <p className="text-sm leading-6 text-muted-foreground">
          Password sign-in is not set up for this account. Use the provider you signed in with.
        </p>
      )}
    </div>
  )
}
