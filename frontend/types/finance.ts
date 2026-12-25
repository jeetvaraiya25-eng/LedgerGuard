export type Page<T> = {
  items: T[]
  page: number
  page_size: number
  total: number
}

export type Dataset = {
  id: string
  workspace_id: string
  name: string
  fingerprint: string
  record_count: number
  currency?: string | null
  created_at: string | null
}

export type FinancialRecord = {
  record_id: string
  source_type: string
  amount_cents: number
  currency: string
  booked_on: string
  counterparty: string
  reference: string
  description: string
  direction: string
}

export type ReconciliationRun = {
  id: string
  workspace_id: string
  dataset_id: string
  status: string
  processing_mode: string
  fingerprint: string
  policy_version: string
  matching_policy: string
  progress_done: number
  progress_total: number
  model_calls_reserved: number
  model_calls_completed: number
  reused?: boolean
  model_calls_limit: number
  input_tokens: number
  output_tokens: number
  cost_known: boolean
  error_category: string | null
  recovery_count: number
  created_at: string | null
  started_at: string | null
  completed_at: string | null
}

export type Decision = {
  id: string
  decision_key: string
  record_ids: string[]
  rule_id: string | null
  auto_resolved: boolean
  human_authorized: boolean
  authorization_source: string | null
  outstanding_cents: number
  outstanding_known?: boolean
  discrepancy_cents: number
  observed_shortfall_cents?: number | null
  missing_evidence_cents?: number | null
  unresolved_exposure_cents?: number | null
  unresolved_exposure_known?: boolean
  authorized_allocation_cents?: number
  currency?: string | null
  duplicate_record_ids: string[]
  explanation: string | null
  created_at?: string | null
}

export type ReviewItem = {
  id: string
  run_id: string
  reason_code: string
  explanation: string
  status: string
  record_ids: string[]
  candidate_record_ids: string[]
  invoice_record_ids?: string[]
  outstanding_cents: number
  outstanding_known?: boolean
  discrepancy_cents: number
  observed_shortfall_cents?: number | null
  missing_evidence_cents?: number | null
  unresolved_exposure_cents?: number | null
  unresolved_exposure_known?: boolean
  currency?: string | null
  verifier_verdict: string | null
  integrity_verdict: string | null
  evidence: unknown
  created_at: string
  actionable?: boolean
  superseded?: boolean
  superseded_reason?: string | null
  decision_comment?: string | null
  decision_action?: string | null
  decided_at?: string | null
}

export type AuditItem = {
  id: string
  run_id: string | null
  actor_type: string | null
  actor_id: string | null
  event_type: string
  resource_type: string | null
  resource_id: string | null
  metadata: Record<string, unknown> | null
  created_at: string | null
}

export type ExecutionItem = {
  id: string
  sequence: number
  event_type: string
  payload: Record<string, unknown>
  created_at: string | null
}

export type WorkspaceSummary = {
  workspace_id: string
  dataset_count: number
  run_count: number
  record_count: number
  current_run_count?: number
  authorized_automatic: number
  human_authorized: number
  authorized_allocation_cents?: number | null
  pending_reviews: number
  historical_open_reviews?: number
  outstanding_cents: number | null
  outstanding_known?: boolean
  outstanding_unknown_decisions?: number
  discrepancy_cents: number | null
  discrepancy_count: number
  observed_shortfall_cents?: number | null
  observed_shortfall_unknown?: number
  unresolved_exposure_cents?: number | null
  unresolved_exposure_unknown?: number
  amounts_available?: boolean
  currency?: string | null
  duplicate_exceptions: number
  unmatched_records: number
  processing_mode: string | null
  model_usage: {
    reserved: number
    completed: number
    input_tokens: number
    output_tokens: number
    cost_known: boolean
  }
  recovery_events: number
  recent_activity: AuditItem[]
  aggregate_notes: Record<string, string>
}

export type RowError = { row: number; field: string; message: string }
