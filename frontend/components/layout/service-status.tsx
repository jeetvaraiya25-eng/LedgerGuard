"use client"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingState } from "@/components/shared/loading-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { useServiceStatus } from "@/hooks/use-service-status"

export function ServiceStatus() {
  const status = useServiceStatus()

  if (status.state === "loading") {
    return <LoadingState label="Checking the local API" />
  }

  if (status.state === "unavailable") {
    return <ErrorState title="API unavailable" description={status.message} />
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <StatusBadge tone="success">Process responded</StatusBadge>
        <StatusBadge tone={status.readiness.status === "ready" ? "success" : "warning"}>
          {status.readiness.status === "ready" ? "Database check succeeded" : "Database check failed"}
        </StatusBadge>
      </div>
      <p className="text-sm leading-6 text-muted-foreground">
        Service {status.health.service}, version {status.health.version}. This preview does not show connection details.
      </p>
    </div>
  )
}
