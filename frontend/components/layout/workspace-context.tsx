"use client"

import { createContext, useContext, useEffect, useMemo, useState } from "react"

import { ApiError } from "@/lib/api/client"
import { listWorkspaces } from "@/lib/api/finance"
import { normalizeCurrency } from "@/lib/currency"
import { createBrowserSupabase } from "@/lib/supabase/browser"
import { clearResourceCache } from "@/hooks/use-resource"

function previewCurrency(): string {
  if (typeof window === "undefined") return "USD"
  return normalizeCurrency(new URLSearchParams(window.location.search).get("currency")) ?? "USD"
}

export type WorkspaceValue = {
  mode: "live" | "preview"
  status: "loading" | "ready" | "error" | "empty" | "unconfigured"
  owner: string | null
  email: string | null
  token: string | null
  workspaces: { id: string; name: string; currency?: string }[]
  workspaceId: string | null
  workspaceName: string | null
  workspaceCurrency: string | null
  error: string | null
  selectWorkspace: (id: string) => void
  refresh: () => void
}

const WorkspaceContext = createContext<WorkspaceValue | null>(null)

export function WorkspaceProvider({
  mode,
  children,
}: {
  mode: "live" | "preview"
  children: React.ReactNode
}) {
  const [owner, setOwner] = useState("")
  const [email, setEmail] = useState<string | null>(mode === "preview" ? "preview@example.com" : null)
  const [token, setToken] = useState<string | null>(null)
  const [workspaces, setWorkspaces] = useState<{ id: string; name: string; currency?: string }[]>(
    mode === "preview" ? [{ id: "preview", name: "Sample workspace", currency: "USD" }] : [],
  )
  useEffect(() => {
    if (mode !== "preview") return
    const sync = () => {
      const currency = previewCurrency()
      setWorkspaces([{ id: "preview", name: "Sample workspace", currency }])
    }
    sync()
    window.addEventListener("popstate", sync)
    return () => window.removeEventListener("popstate", sync)
  }, [mode])
  const [workspaceId, setWorkspaceId] = useState<string | null>(mode === "preview" ? "preview" : null)
  const [status, setStatus] = useState<WorkspaceValue["status"]>(mode === "preview" ? "ready" : "loading")
  const [error, setError] = useState<string | null>(null)
  const [generation, setGeneration] = useState(0)

  useEffect(() => {
    if (mode === "preview") {
      return
    }
    const supabase = createBrowserSupabase()
    let active = true
    const listener = supabase?.auth.onAuthStateChange((event, session) => {
      if (event === "TOKEN_REFRESHED" && session) setToken(session.access_token)
      if (event === "SIGNED_OUT") {
        clearResourceCache()
        setToken(null)
        setWorkspaces([])
        setWorkspaceId(null)
        window.location.replace("/login")
      }
    })
    // Bound session initialization as well as the API request. Ignore late
    // responses after a timeout so they cannot overwrite a retry.
    if (generation > 0) queueMicrotask(() => { if (active) setStatus("loading") })
    const timer = window.setTimeout(() => {
      active = false
      setError("The reconciliation service did not answer in time. It may still be starting. Try again.")
      setStatus("error")
    }, 90000)
    void (async () => {
      await Promise.resolve()
      if (!active) {
        return
      }
      if (!supabase) {
        setStatus("unconfigured")
        setError("Supabase is not configured for this frontend.")
        return
      }
      const { data: sessionData } = await supabase.auth.getSession()
      if (!active) {
        return
      }
      const accessToken = sessionData.session?.access_token ?? null
      const subject = sessionData.session?.user.id
      if (!accessToken || !subject) {
        setStatus("error")
        setError("Sign-in did not keep a session in this browser.")
        return
      }
      try {
        // The API independently verifies the JWT. Publish neither result until
        // the auth server and every returned workspace agree on the owner.
        const [identity, listed] = await Promise.all([
          supabase.auth.getUser(accessToken),
          listWorkspaces(accessToken, subject),
        ])
        if (!active) return
        const user = identity.data.user
        if (identity.error || !user || user.id !== subject) {
          setStatus("error")
          setError("Could not verify your session. Please sign in again.")
          return
        }
        setEmail(user.email ?? null)
        setToken(accessToken)
        let saved: string | null = null
        try { saved = localStorage.getItem("ledgerguard.workspace." + subject) } catch { /* Private storage disabled. */ }
        if (!active) {
          return
        }
        setOwner(subject)
        setWorkspaces(listed)
        setWorkspaceId(listed.find(item => item.id === saved)?.id ?? listed[0]?.id ?? null)
        setStatus(listed.length === 0 ? "empty" : "ready")
        setError(null)
      } catch (caught) {
        if (!active) {
          return
        }
        setStatus("error")
        setError(caught instanceof ApiError ? caught.message : "The workspace list is unavailable.")
      }
    })().catch(() => {
      if (active) {
        setStatus("error")
        setError("Could not verify your session. Try again.")
      }
    }).finally(() => window.clearTimeout(timer))
    return () => {
      window.clearTimeout(timer)
      listener?.data.subscription.unsubscribe()
      active = false
    }
  }, [mode, generation])

  const value = useMemo<WorkspaceValue>(() => {
    const selected = workspaces.find((item) => item.id === workspaceId) ?? null
    return {
      mode,
      status,
      owner: owner || null,
      email,
      token,
      workspaces,
      workspaceId,
      workspaceName: selected?.name ?? null,
      workspaceCurrency: selected?.currency ?? (selected ? "USD" : null),
      error,
      selectWorkspace: (id) => {
        if (!workspaces.some(item => item.id === id)) return
        setWorkspaceId(id)
        if (owner) {
          try { localStorage.setItem("ledgerguard.workspace." + owner, id) } catch { /* Keep the in-memory selection. */ }
        }
      },
      refresh: () => setGeneration((item) => item + 1),
    }
  }, [owner, mode, status, email, token, workspaces, workspaceId, error])

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function useWorkspace() {
  const value = useContext(WorkspaceContext)
  if (!value) {
    throw new Error("WorkspaceProvider is missing.")
  }
  return value
}
