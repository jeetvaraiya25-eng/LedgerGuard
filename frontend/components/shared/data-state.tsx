import { ErrorState } from "@/components/shared/error-state"
import { LoadingState } from "@/components/shared/loading-state"

export function DataState({
  status,
  error,
  onRetry,
  children,
}: {
  status: "idle" | "loading" | "ready" | "error"
  error?: { message: string; code?: string } | null
  onRetry?: () => void
  children: React.ReactNode
}) {
  if (status === "loading" || status === "idle") {
    return <LoadingState label="Loading workspace data" />
  }
  if (status === "error") {
    const failed = error?.code === "database_unavailable" || error?.code === "unavailable" || error?.code === "auth_unavailable"
    return (
      <div>
        <ErrorState
          title={failed ? "The service did not respond" : "The request was not accepted"}
          description={
            failed
              ? "This is a failed request, not an empty workspace."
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
