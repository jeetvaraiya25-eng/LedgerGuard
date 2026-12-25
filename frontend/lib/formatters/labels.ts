import type { StatusTone } from "@/lib/status"

export function lifecycleTone(status: string): StatusTone {
  if (status === "COMPLETED") return "success"
  if (status === "COMPLETED_WITH_REVIEW") return "warning"
  if (status === "FAILED") return "error"
  if (status === "CANCELLED") return "neutral"
  if (status === "PROCESSING" || status === "QUEUED") return "pending"
  return "neutral"
}

export function lifecycleLabel(status: string): string {
  const labels: Record<string, string> = {
    QUEUED: "Queued",
    PROCESSING: "Processing",
    COMPLETED: "Completed",
    COMPLETED_WITH_REVIEW: "Completed with review",
    CANCELLED: "Cancelled",
    FAILED: "Failed",
  }
  return labels[status] ?? status
}

export function modeLabel(mode: string | null | undefined): string {
  const labels: Record<string, string> = {
    NORMAL: "Normal",
    FALLBACK_MODEL: "Fallback model",
    SECONDARY_PROVIDER: "Secondary provider",
    DETERMINISTIC_ONLY: "Deterministic only",
  }
  return mode ? (labels[mode] ?? mode) : "Not recorded"
}

export function sourceLabel(source: string): string {
  const labels: Record<string, string> = {
    bank_statement: "Bank",
    ledger: "Ledger",
    invoice: "Invoice",
  }
  return labels[source] ?? source
}

export function reviewLabel(status: string): string {
  const labels: Record<string, string> = {
    OPEN: "Open",
    APPROVED: "Approved",
    REJECTED: "Rejected",
    NEEDS_INVESTIGATION: "Needs investigation",
    UNRESOLVED: "Unresolved",
  }
  return labels[status] ?? status
}

export function auditDescription(eventType: string): string {
  const labels: Record<string, string> = {
    dataset_created: "Dataset created",
    file_ingested: "File ingested",
    validation_failed: "Validation failed",
    run_created: "Reconciliation queued",
    run_cancellation_requested: "Cancellation requested",
    worker_claimed: "Worker claimed the job",
    automatic_authorization: "Automatic authorization",
    authorization_rejected: "Authorization rejected",
    review_created: "Review opened",
    review_decided: "Review decided",
    human_authorization: "Human authorization",
    run_completed: "Run completed",
    run_failed: "Run failed",
    chaos_experiment_simulated: "Simulated chaos experiment",
  }
  return labels[eventType] ?? eventType.replaceAll("_", " ")
}

export function reviewCommentError(comment: string): string | null {
  if (comment.trim().length < 12) {
    return "The comment must explain the decision in at least 12 characters."
  }
  return null
}

export function eventLabel(eventType: string, payload?: Record<string, unknown> | null): string {
  const category = typeof payload?.error_category === "string" ? payload.error_category : ""
  if (eventType === "model_skipped" || category === "intentional_skip") {
    return "Model intentionally skipped"
  }
  if (eventType === "provider_not_configured" || (eventType === "model_request_failed" && category === "missing_configuration")) {
    return "Provider not configured"
  }
  if (eventType === "budget_exhausted") {
    return "Model budget exhausted"
  }
  if (eventType === "model_request_failed") {
    return "Provider request failed"
  }
  return sentenceLabel(eventType)
}

export function actorLabel(actor: string | null | undefined): string {
  const labels: Record<string, string> = {
    user: "Person",
    worker: "Worker",
    system: "System",
  }
  return actor ? (labels[actor] ?? actor) : "System"
}

export function sentenceLabel(value: string): string {
  const text = value.replaceAll("_", " ").trim().toLowerCase()
  return text ? text[0].toUpperCase() + text.slice(1) : value
}

export function verdictLabel(verdict: string): string {
  const labels: Record<string, string> = {
    SUPPORTED: "Supported",
    UNSUPPORTED: "Not supported",
    INSUFFICIENT_EVIDENCE: "Insufficient evidence",
    CONFLICTING_EVIDENCE: "Conflicting evidence",
    INVALID_PROPOSAL: "Invalid proposal",
    PASS: "Passed",
    FAIL: "Failed",
    REVIEW: "Needs review",
  }
  return labels[verdict] ?? sentenceLabel(verdict)
}

export function resourceLabel(resource: string | null | undefined): string {
  const labels: Record<string, string> = {
    reconciliation_run: "Reconciliation",
    reconciliation_decision: "Decision",
    reconciliation_job: "Job",
    review_request: "Review",
    dataset: "Dataset",
    financial_record: "Record",
    workspace: "Workspace",
  }
  return resource ? (labels[resource] ?? sentenceLabel(resource)) : "Reconciliation"
}
