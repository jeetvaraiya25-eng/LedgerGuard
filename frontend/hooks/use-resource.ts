"use client"

import { useEffect, useRef, useState } from "react"

import { ApiError } from "@/lib/api/client"

export type Resource<T> =
  | { status: "idle" | "loading"; data: null; error: null }
  | { status: "ready"; data: T; error: null }
  | { status: "error"; data: null; error: ApiError }

const resourceCache = new Map<string, unknown>()

export function clearResourceCache() {
  resourceCache.clear()
}

function cachedValue<T>(key: string): T | undefined {
  return resourceCache.has(key) ? resourceCache.get(key) as T : undefined
}

export function useResource<T>(enabled: boolean, key: string, load: () => Promise<T>): Resource<T> & { reload: () => void } {
  const loadRef = useRef(load)
  const [generation, setGeneration] = useState(0)
  const [activeKey, setActiveKey] = useState(key)
  const [state, setState] = useState<Resource<T>>(() => {
    const cached = cachedValue<T>(key)
    return cached === undefined ? { status: "idle", data: null, error: null } : { status: "ready", data: cached, error: null }
  })
  if (key !== activeKey) {
    const cached = cachedValue<T>(key)
    setActiveKey(key)
    setState(cached === undefined ? { status: "idle", data: null, error: null } : { status: "ready", data: cached, error: null })
  }

  useEffect(() => {
    loadRef.current = load
  }, [load])

  useEffect(() => {
    if (!enabled) {
      return
    }
    let active = true
    const requestKey = key
    void (async () => {
      await Promise.resolve()
      if (!active) {
        return
      }
      const cached = cachedValue<T>(requestKey)
      if (cached === undefined) {
        setState({ status: "loading", data: null, error: null })
      } else {
        setState({ status: "ready", data: cached, error: null })
      }
      try {
        const data = await loadRef.current()
        if (!active || requestKey !== key) {
          return
        }
        resourceCache.set(requestKey, data)
        setState({ status: "ready", data, error: null })
      } catch (error: unknown) {
        if (!active || requestKey !== key) {
          return
        }
        const wrapped = error instanceof ApiError
          ? error
          : new ApiError("The LedgerGuard API is unavailable.", null, "unavailable")
        if (cachedValue<T>(requestKey) === undefined) {
          setState({ status: "error", data: null, error: wrapped })
        }
      }
    })()
    return () => {
      active = false
    }
  }, [enabled, key, generation])

  return { ...state, reload: () => setGeneration((value) => value + 1) }
}
