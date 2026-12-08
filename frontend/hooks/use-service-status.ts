"use client"

import { useEffect, useState } from "react"

import { ApiError, getHealth, getReadiness } from "@/lib/api/client"
import type { HealthResponse, ReadinessResponse } from "@/types/api"

type ServiceStatus =
  | { state: "loading" }
  | { state: "ready"; health: HealthResponse; readiness: ReadinessResponse }
  | { state: "unavailable"; message: string }

export function useServiceStatus(): ServiceStatus {
  const [status, setStatus] = useState<ServiceStatus>({ state: "loading" })

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const [health, readiness] = await Promise.all([getHealth(), getReadiness()])
        if (!cancelled) {
          setStatus({ state: "ready", health, readiness })
        }
      } catch (error) {
        if (cancelled) {
          return
        }
        const message =
          error instanceof ApiError
            ? error.message
            : "The LedgerGuard API is unavailable."
        setStatus({ state: "unavailable", message })
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [])

  return status
}
