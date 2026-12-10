"use client"

import { createContext, useContext, useEffect, useMemo, useState } from "react"

import { ApiError } from "@/lib/api/client"
import { listWorkspaces } from "@/lib/api/finance"
import { createBrowserSupabase } from "@/lib/supabase/browser"

export type WorkspaceValue = {
  mode: "live" | "preview"
  status: "loading" | "ready" | "error" | "empty" | "unconfigured"
  email: string | null
  token: string | null
  workspaces: { id: string; name: string }[]
  workspaceId: string | null
  workspaceName: string | null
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
  const [email, setEmail] = useState<string | null>(mode === "preview" ? "preview@example.com" : null)
  const [token, setToken] = useState<string | null>(null)
  const [workspaces, setWorkspaces] = useState<{ id: string; name: string }[]>(
    mode === "preview" ? [{ id: "preview", name: "Demonstration workspace" }] : [],
  )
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
      const { data: userData } = await supabase.auth.getUser()
      const { data: sessionData } = await supabase.auth.getSession()
      if (!active) {
        return
      }
      const accessToken = sessionData.session?.access_token ?? null
      setEmail(userData.user?.email ?? null)
      setToken(accessToken)
      if (!accessToken) {
        setStatus("error")
        setError("Sign-in did not keep a session in this browser.")
        return
      }
      try {
        const listed = await listWorkspaces(accessToken)
        if (!active) {
          return
        }
        setWorkspaces(listed)
        setWorkspaceId((current) => current && listed.some((item) => item.id === current) ? current : (listed[0]?.id ?? null))
        setStatus(listed.length === 0 ? "empty" : "ready")
        setError(null)
      } catch (caught) {
        if (!active) {
          return
        }
        setStatus("error")
        setError(caught instanceof ApiError ? caught.message : "The workspace list is unavailable.")
      }
    })()
    return () => {
      active = false
    }
  }, [mode, generation])

  const value = useMemo<WorkspaceValue>(() => {
    const selected = workspaces.find((item) => item.id === workspaceId) ?? null
    return {
      mode,
      status,
      email,
      token,
      workspaces,
      workspaceId,
      workspaceName: selected?.name ?? null,
      error,
      selectWorkspace: setWorkspaceId,
      refresh: () => setGeneration((item) => item + 1),
    }
  }, [mode, status, email, token, workspaces, workspaceId, error])

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function useWorkspace() {
  const value = useContext(WorkspaceContext)
  if (!value) {
    throw new Error("WorkspaceProvider is missing.")
  }
  return value
}
