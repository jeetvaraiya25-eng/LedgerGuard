"use client"

import { useEffect, useRef, useState } from "react"

import { ApiError } from "@/lib/api/client"

export type Resource<T> =
  | { status: "idle" | "loading"; data: null; error: null }
  | { status: "ready"; data: T; error: null }
  | { status: "error"; data: null; error: ApiError }

export function useResource<T>(enabled: boolean, key: string, load: () => Promise<T>): Resource<T> & { reload: () => void } {
  const loadRef = useRef(load)
  const [generation, setGeneration] = useState(0)
  const [state, setState] = useState<Resource<T>>({ status: "idle", data: null, error: null })

  useEffect(() => {
    loadRef.current = load
  }, [load])

  useEffect(() => {
    if (!enabled) {
      return
    }
    let active = true
    void (async () => {
      await Promise.resolve()
      if (!active) {
        return
      }
      setState({ status: "loading", data: null, error: null })
      try {
        const data = await loadRef.current()
        if (active) {
          setState({ status: "ready", data, error: null })
        }
      } catch (error: unknown) {
        if (!active) {
          return
        }
        const wrapped = error instanceof ApiError
          ? error
          : new ApiError("The LedgerGuard API is unavailable.", null, "unavailable")
        setState({ status: "error", data: null, error: wrapped })
      }
    })()
    return () => {
      active = false
    }
  }, [enabled, key, generation])

  return { ...state, reload: () => setGeneration((value) => value + 1) }
}
