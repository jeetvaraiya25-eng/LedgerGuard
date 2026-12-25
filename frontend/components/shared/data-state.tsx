import { ErrorState } from "@/components/shared/error-state"
import { DashboardSkeleton } from "@/components/layout/dashboard-skeleton"

export function DataState({
  compact,
  status,
  error,
  onRetry,
  children,
}: {
  compact?: boolean
  status: "idle" | "loading" | "ready" | "error"
  error?: { message: string; code?: string } | null
  onRetry?: () => void
  children: React.ReactNode
}) {
  if (status === "loading" || status === "idle") {
    return (
      <div>
        <p className="mb-3 text-sm text-muted-foreground" role="status">
          Waiting for the reconciliation service. A sleeping free instance can take up to a minute to answer.
        </p>
        <DashboardSkeleton compact={compact} />
      </div>
    )
  }
  if (status === "error") {
    const failed = error?.code === "database_unavailable" || error?.code === "unavailable" || error?.code === "auth_unavailable" || error?.code === "timeout"
    return (
      <div>
        <ErrorState
          title={failed ? "The service did not respond" : "The request was not accepted"}
          description={
            failed
              ? "The service may still be starting. This is a failed request, not a finished reconciliation and not an empty workspace."
              : (error?.message ?? "The request was not accepted.")
          }
        />
        {onRetry ? (
          <button type="button" className="mt-3 text-sm font-medium text-primary underline" onClick={onRetry}>
            Try again
          </button>
        ) : null}
      </div>
    )
  }
  return children
}
