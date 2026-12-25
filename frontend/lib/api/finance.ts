import { ApiError, apiRequest, resolveApiBaseUrl } from "@/lib/api/client"
import type {
  AuditItem,
  Dataset,
  Decision,
  ExecutionItem,
  FinancialRecord,
  Page,
  ReconciliationRun,
  ReviewItem,
  RowError,
  WorkspaceSummary,
} from "@/types/finance"

function asRecord(value: unknown, label: string): Record<string, unknown> {
  if (!value || typeof value !== "object") {
    throw new ApiError(`The ${label} response was not recognized.`, null, "invalid_response")
  }
  return value as Record<string, unknown>
}

function text(value: unknown): string | null {
  return typeof value === "string" ? value : null
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isSafeInteger(value) ? value : null
}

function page<T>(value: unknown, map: (item: unknown) => T): Page<T> {
  const record = asRecord(value, "page")
  if (!Array.isArray(record.items) || typeof record.page !== "number" || typeof record.total !== "number") {
    throw new ApiError("The page response was not recognized.", null, "invalid_response")
  }
  return {
    items: record.items.map(map),
    page: record.page,
    page_size: typeof record.page_size === "number" ? record.page_size : record.items.length,
    total: record.total,
  }
}

function dataset(value: unknown): Dataset {
  const row = asRecord(value, "dataset")
  const count = num(row.record_count)
  if (typeof row.id !== "string" || typeof row.name !== "string" || count === null) {
    throw new ApiError("The dataset response was not recognized.", null, "invalid_response")
  }
  return {
    id: row.id,
    workspace_id: String(row.workspace_id ?? ""),
    name: row.name,
    fingerprint: String(row.fingerprint ?? ""),
    record_count: count,
    currency: text(row.currency) ?? "USD",
    created_at: text(row.created_at),
  }
}

function run(value: unknown): ReconciliationRun {
  const row = asRecord(value, "run")
  if (typeof row.id !== "string" || typeof row.status !== "string") {
    throw new ApiError("The run response was not recognized.", null, "invalid_response")
  }
  return {
    id: row.id,
    workspace_id: String(row.workspace_id ?? ""),
    dataset_id: String(row.dataset_id ?? ""),
    status: row.status,
    processing_mode: String(row.processing_mode ?? ""),
    fingerprint: String(row.fingerprint ?? ""),
    policy_version: String(row.policy_version ?? ""),
    matching_policy: String(row.matching_policy ?? ""),
    progress_done: num(row.progress_done) ?? 0,
    progress_total: num(row.progress_total) ?? 0,
    model_calls_reserved: num(row.model_calls_reserved) ?? 0,
    model_calls_completed: num(row.model_calls_completed) ?? 0,
    reused: row.reused === true,
    model_calls_limit: num(row.model_calls_limit) ?? 0,
    input_tokens: num(row.input_tokens) ?? 0,
    output_tokens: num(row.output_tokens) ?? 0,
    cost_known: row.cost_known === true,
    error_category: text(row.error_category),
    recovery_count: num(row.recovery_count) ?? 0,
    created_at: text(row.created_at),
    started_at: text(row.started_at),
    completed_at: text(row.completed_at),
  }
}

function decision(value: unknown): Decision {
  const row = asRecord(value, "decision")
  return {
    id: String(row.id ?? ""),
    decision_key: String(row.disposition ?? row.decision_key ?? ""),
    record_ids: Array.isArray(row.record_ids) ? row.record_ids.map(String) : [],
    rule_id: text(row.rule_id),
    auto_resolved: row.auto_resolved === true,
    human_authorized: row.human_authorized === true,
    authorization_source: text(row.authorization_source),
    outstanding_cents: num(row.outstanding_cents) ?? 0,
    outstanding_known: row.outstanding_known === true,
    discrepancy_cents: num(row.discrepancy_cents) ?? 0,
    observed_shortfall_cents: num(row.observed_shortfall_cents),
    missing_evidence_cents: num(row.missing_evidence_cents),
    unresolved_exposure_cents: num(row.unresolved_exposure_cents),
    unresolved_exposure_known: row.unresolved_exposure_known === true,
    authorized_allocation_cents: num(row.authorized_allocation_cents) ?? 0,
    currency: text(row.currency) ?? "USD",
    duplicate_record_ids: Array.isArray(row.duplicate_record_ids) ? row.duplicate_record_ids.map(String) : [],
    explanation: text(row.explanation),
    created_at: text(row.created_at),
  }
}

function review(value: unknown): ReviewItem {
  const row = asRecord(value, "review")
  return {
    id: String(row.id ?? ""),
    run_id: String(row.run_id ?? ""),
    reason_code: String(row.reason_code ?? ""),
    explanation: String(row.explanation ?? ""),
    status: String(row.status ?? ""),
    record_ids: Array.isArray(row.record_ids) ? row.record_ids.map(String) : [],
    candidate_record_ids: Array.isArray(row.candidate_record_ids) ? row.candidate_record_ids.map(String) : [],
    invoice_record_ids: Array.isArray(row.invoice_record_ids) ? row.invoice_record_ids.map(String) : [],
    outstanding_cents: num(row.outstanding_cents) ?? 0,
    outstanding_known: row.outstanding_known === true,
    discrepancy_cents: num(row.discrepancy_cents) ?? 0,
    observed_shortfall_cents: num(row.observed_shortfall_cents),
    missing_evidence_cents: num(row.missing_evidence_cents),
    unresolved_exposure_cents: num(row.unresolved_exposure_cents),
    unresolved_exposure_known: row.unresolved_exposure_known === true,
    currency: text(row.currency) ?? "USD",
    verifier_verdict: text(row.verifier_verdict),
    integrity_verdict: text(row.integrity_verdict),
    evidence: row.evidence ?? null,
    created_at: String(row.created_at ?? ""),
    actionable: row.actionable === true,
    superseded: row.superseded === true,
    superseded_reason: text(row.superseded_reason),
    decision_comment: text(row.decision_comment),
    decision_action: text(row.decision_action),
    decided_at: text(row.decided_at),
  }
}

function audit(value: unknown): AuditItem {
  const row = asRecord(value, "audit")
  const metadata = row.metadata && typeof row.metadata === "object" ? (row.metadata as Record<string, unknown>) : null
  return {
    id: String(row.id ?? ""),
    run_id: text(row.run_id),
    actor_type: text(row.actor_type),
    actor_id: text(row.actor_id),
    event_type: String(row.event_type ?? ""),
    resource_type: text(row.resource_type),
    resource_id: text(row.resource_id),
    metadata,
    created_at: text(row.created_at),
  }
}

function event(value: unknown): ExecutionItem {
  const row = asRecord(value, "event")
  const payload = row.payload && typeof row.payload === "object" ? (row.payload as Record<string, unknown>) : {}
  return {
    id: String(row.id ?? ""),
    sequence: num(row.sequence) ?? 0,
    event_type: String(row.event_type ?? ""),
    payload,
    created_at: text(row.created_at),
  }
}

function recordRow(value: unknown): FinancialRecord {
  const row = asRecord(value, "record")
  const amount = num(row.amount_cents)
  if (typeof row.record_id !== "string" || amount === null) {
    throw new ApiError("A financial record was not recognized.", null, "invalid_response")
  }
  return {
    record_id: row.record_id,
    source_type: String(row.source_type ?? ""),
    amount_cents: amount,
    currency: String(row.currency ?? ""),
    booked_on: String(row.booked_on ?? ""),
    counterparty: String(row.counterparty ?? ""),
    reference: String(row.reference ?? ""),
    description: String(row.description ?? ""),
    direction: String(row.direction ?? ""),
  }
}

export async function listWorkspaces(token: string, owner: string): Promise<{ id: string; name: string; currency: string }[]> {
  const payload = await apiRequest("/workspaces", { accessToken: token })
  if (!Array.isArray(payload)) {
    throw new ApiError("The workspace list was not recognized.", null, "invalid_response")
  }
  return payload.flatMap((item) => {
    const row = asRecord(item, "workspace")
    if (row.owner_id !== owner || typeof row.id !== "string" || typeof row.name !== "string") {
      throw new ApiError("Workspace ownership could not be verified.", null, "invalid_response")
    }
    return [{ id: row.id, name: row.name, currency: typeof row.currency === "string" && row.currency ? row.currency : "USD" }]
  })
}

export async function getSummary(token: string, workspaceId: string): Promise<WorkspaceSummary> {
  const row = asRecord(await apiRequest(`/workspaces/${workspaceId}/summary`, { accessToken: token }), "summary")
  const usage = asRecord(row.model_usage, "usage")
  const notes = row.aggregate_notes && typeof row.aggregate_notes === "object"
    ? (row.aggregate_notes as Record<string, string>)
    : {}
  return {
    workspace_id: String(row.workspace_id ?? workspaceId),
    dataset_count: num(row.dataset_count) ?? 0,
    run_count: num(row.run_count) ?? 0,
    record_count: num(row.record_count) ?? 0,
    current_run_count: num(row.current_run_count) ?? 0,
    authorized_automatic: num(row.authorized_automatic) ?? 0,
    human_authorized: num(row.human_authorized) ?? 0,
    authorized_allocation_cents: num(row.authorized_allocation_cents),
    pending_reviews: num(row.pending_reviews) ?? 0,
    historical_open_reviews: num(row.historical_open_reviews) ?? 0,
    outstanding_cents: num(row.outstanding_cents),
    outstanding_known: row.outstanding_known === true,
    outstanding_unknown_decisions: num(row.outstanding_unknown_decisions) ?? 0,
    discrepancy_cents: num(row.discrepancy_cents),
    discrepancy_count: num(row.discrepancy_count) ?? 0,
    observed_shortfall_cents: num(row.observed_shortfall_cents),
    observed_shortfall_unknown: num(row.observed_shortfall_unknown) ?? 0,
    unresolved_exposure_cents: num(row.unresolved_exposure_cents),
    unresolved_exposure_unknown: num(row.unresolved_exposure_unknown) ?? 0,
    amounts_available: row.amounts_available !== false,
    currency: text(row.currency) ?? "USD",
    duplicate_exceptions: num(row.duplicate_exceptions) ?? 0,
    unmatched_records: num(row.unmatched_records) ?? 0,
    processing_mode: text(row.processing_mode),
    model_usage: {
      reserved: num(usage.reserved) ?? 0,
      completed: num(usage.completed) ?? 0,
      input_tokens: num(usage.input_tokens) ?? 0,
      output_tokens: num(usage.output_tokens) ?? 0,
      cost_known: usage.cost_known === true,
    },
    recovery_events: num(row.recovery_events) ?? 0,
    recent_activity: Array.isArray(row.recent_activity) ? row.recent_activity.map(audit) : [],
    aggregate_notes: notes,
  }
}

export function listDatasets(token: string, workspaceId: string, pageNumber = 1) {
  return apiRequest(`/workspaces/${workspaceId}/datasets?page=${pageNumber}&page_size=50`, { accessToken: token }).then((value) => page(value, dataset))
}

export function createDataset(token: string, workspaceId: string, name: string) {
  return apiRequest(`/workspaces/${workspaceId}/datasets`, { method: "POST", accessToken: token, body: { name } }).then(dataset)
}

export function createSample(token: string, workspaceId: string, name: string) {
  return apiRequest(`/workspaces/${workspaceId}/datasets/sample`, {
    method: "POST",
    accessToken: token,
    body: { name, seed: 12 },
  }).then(dataset)
}

export function listRecords(token: string, datasetId: string, pageNumber = 1) {
  return apiRequest(`/datasets/${datasetId}/records?page=${pageNumber}&page_size=100`, { accessToken: token }).then((value) => page(value, recordRow))
}

export function listRuns(token: string, workspaceId: string, pageNumber = 1) {
  return apiRequest(`/workspaces/${workspaceId}/runs?page=${pageNumber}&page_size=50`, { accessToken: token }).then((value) => page(value, run))
}

export function getRun(token: string, runId: string) {
  return apiRequest(`/runs/${runId}`, { accessToken: token }).then(run)
}

export type RunNotice = {
  dataset_id: string
  requires_fresh_reconciliation_confirmation: boolean
  human_authorized_decisions: number
  latest_completed_run_id: string | null
  notices: string[]
}

export async function getRunNotice(token: string, datasetId: string): Promise<RunNotice> {
  const row = asRecord(await apiRequest(`/datasets/${datasetId}/run-notice`, { accessToken: token }), "run notice")
  return {
    dataset_id: String(row.dataset_id ?? datasetId),
    requires_fresh_reconciliation_confirmation: row.requires_fresh_reconciliation_confirmation === true,
    human_authorized_decisions: num(row.human_authorized_decisions) ?? 0,
    latest_completed_run_id: text(row.latest_completed_run_id),
    notices: Array.isArray(row.notices) ? row.notices.map(String) : [],
  }
}

export function createRun(token: string, datasetId: string, modelCallLimit: number, requestId?: string, confirmFreshReconciliation = false) {
  return apiRequest(`/datasets/${datasetId}/runs`, {
    method: "POST",
    accessToken: token,
    body: { model_call_limit: modelCallLimit, request_id: requestId, confirm_fresh_reconciliation: confirmFreshReconciliation },
  }).then(run)
}

export function cancelRun(token: string, runId: string) {
  return apiRequest(`/runs/${runId}/cancel`, { method: "POST", accessToken: token }).then(run)
}

export function listDecisions(token: string, runId: string, pageNumber = 1) {
  return apiRequest(`/runs/${runId}/decisions?page=${pageNumber}&page_size=50`, { accessToken: token }).then((value) => page(value, decision))
}

export function listReviews(token: string, workspaceId: string, status?: string, scope = "current") {
  const query = `${status ? `&status=${encodeURIComponent(status)}` : ""}&scope=${encodeURIComponent(scope)}`
  return apiRequest(`/workspaces/${workspaceId}/reviews?page=1&page_size=50${query}`, { accessToken: token }).then((value) => page(value, review))
}

export function listAudit(token: string, workspaceId: string, pageNumber = 1) {
  return apiRequest(`/workspaces/${workspaceId}/audit?page=${pageNumber}&page_size=50`, { accessToken: token }).then((value) => page(value, audit))
}

export async function listEvents(token: string, runId: string, after = 0) {
  const row = asRecord(
    await apiRequest(`/runs/${runId}/events?after=${after}&page_size=100`, { accessToken: token }),
    "events",
  )
  return {
    items: Array.isArray(row.items) ? row.items.map(event) : [],
    runStatus: String(row.run_status ?? ""),
  }
}

export function listInvestigations(token: string, runId: string) {
  return apiRequest(`/runs/${runId}/investigations?page=1&page_size=50`, { accessToken: token }).then((value) =>
    page(value, (item) => {
      const row = asRecord(item, "investigation")
      return {
        id: String(row.id ?? ""),
        outcome: String(row.outcome ?? ""),
        verifier_verdict: text(row.verifier_verdict),
        summary: row.summary ?? null,
      }
    }),
  )
}

export function listIntegrity(token: string, runId: string) {
  return apiRequest(`/runs/${runId}/integrity?page=1&page_size=50`, { accessToken: token }).then((value) =>
    page(value, (item) => {
      const row = asRecord(item, "integrity")
      return {
        id: String(row.id ?? ""),
        verdict: String(row.verdict ?? ""),
        eligible: row.eligible === true,
        failed_checks: Array.isArray(row.failed_checks) ? row.failed_checks.map(String) : [],
        record_ids: Array.isArray(row.record_ids) ? row.record_ids.map(String) : [],
      }
    }),
  )
}

export function decideReview(
  token: string,
  reviewId: string,
  body: {
    action: "approve" | "reject" | "needs_investigation" | "unresolved"
    comment: string
    allocation_record_ids?: string[]
    allocation_invoice_ids?: string[]
    allocation_amounts?: number[]
  },
) {
  return apiRequest(`/reviews/${reviewId}/decision`, { method: "POST", accessToken: token, body }).then(review)
}

export async function uploadSource(
  token: string,
  datasetId: string,
  file: File,
  sourceType: string,
): Promise<{ errors: RowError[] } | { ok: true }> {
  const body = new FormData()
  body.set("file", file)
  body.set("source_type", sourceType)
  const response = await fetch(`${resolveApiBaseUrl()}/datasets/${datasetId}/files`, {
    method: "POST",
    headers: { Accept: "application/json", Authorization: `Bearer ${token}` },
    body,
  })
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const record = payload && typeof payload === "object" ? (payload as Record<string, unknown>) : {}
    const detail = record.detail && typeof record.detail === "object" ? (record.detail as Record<string, unknown>) : {}
    const errors = Array.isArray(detail.errors)
      ? detail.errors.flatMap((item) => {
          const row = asRecord(item, "error")
          return [{ row: num(row.row) ?? 0, field: String(row.field ?? "file"), message: String(row.message ?? "Rejected") }]
        })
      : []
    const message = typeof record.message === "string" ? record.message : "The file was rejected."
    return { errors: errors.length > 0 ? errors : [{ row: 0, field: "file", message }] }
  }
  return { ok: true }
}

export async function runChaosExperiment(token: string, workspaceId: string, scenario: string, seed: number) {
  return apiRequest(`/workspaces/${workspaceId}/chaos/experiments`, {
    method: "POST",
    accessToken: token,
    body: { scenario, seed },
  })
}
