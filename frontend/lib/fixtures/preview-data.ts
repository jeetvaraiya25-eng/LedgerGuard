import type { AuditItem, FinancialRecord, ReconciliationRun, ReviewItem, WorkspaceSummary } from "@/types/finance"

/** Synthetic six-row demonstration used only by the development preview. */

export const previewSummary: WorkspaceSummary = {
  workspace_id: "preview",
  dataset_count: 1,
  run_count: 1,
  record_count: 6,
  authorized_automatic: 1,
  human_authorized: 0,
  pending_reviews: 1,
  outstanding_cents: 6000,
  discrepancy_cents: 6000,
  discrepancy_count: 1,
  duplicate_exceptions: 0,
  unmatched_records: 3,
  processing_mode: "DETERMINISTIC_ONLY",
  model_usage: { reserved: 0, completed: 0, input_tokens: 0, output_tokens: 0, cost_known: false },
  recovery_events: 0,
  recent_activity: [
    {
      id: "preview-audit-1",
      run_id: "preview-run",
      actor_type: "system",
      actor_id: null,
      event_type: "automatic_authorization",
      resource_type: "decision",
      resource_id: "exact-trio",
      metadata: { reference: "INV-100" },
      created_at: "2026-03-01T12:00:00Z",
    },
    {
      id: "preview-audit-2",
      run_id: "preview-run",
      actor_type: "system",
      actor_id: null,
      event_type: "review_created",
      resource_type: "review_request",
      resource_id: "preview-review",
      metadata: { reference: "INV-200" },
      created_at: "2026-03-01T12:00:01Z",
    },
  ],
  aggregate_notes: {
    outstanding_cents: "Demonstration gap: the INV-200 invoice is 10000 cents and the cash rows are 4000 cents. Bank, ledger, and invoice amounts are not added together.",
  },
}

export const previewRun: ReconciliationRun = {
  id: "preview-run",
  workspace_id: "preview",
  dataset_id: "preview-dataset",
  status: "COMPLETED_WITH_REVIEW",
  processing_mode: "DETERMINISTIC_ONLY",
  fingerprint: "preview",
  policy_version: "integrity-v1",
  matching_policy: "cash-v1",
  progress_done: 6,
  progress_total: 6,
  model_calls_reserved: 0,
  model_calls_completed: 0,
  model_calls_limit: 0,
  input_tokens: 0,
  output_tokens: 0,
  cost_known: false,
  error_category: null,
  recovery_count: 0,
  created_at: "2026-03-01T12:00:00Z",
  started_at: "2026-03-01T12:00:00Z",
  completed_at: "2026-03-01T12:00:02Z",
}

export const previewRecords: FinancialRecord[] = [
  { record_id: "demo-bank-100", source_type: "bank_statement", amount_cents: 5000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-100", description: "Supplier payment", direction: "debit" },
  { record_id: "demo-ledger-100", source_type: "ledger", amount_cents: 5000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-100", description: "Supplier payment", direction: "credit" },
  { record_id: "demo-invoice-100", source_type: "invoice", amount_cents: 5000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-100", description: "Supplier invoice", direction: "credit" },
  { record_id: "demo-bank-200", source_type: "bank_statement", amount_cents: 4000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-200", description: "Cash received for the open invoice", direction: "debit" },
  { record_id: "demo-ledger-200", source_type: "ledger", amount_cents: 4000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-200", description: "Cash received for the open invoice", direction: "credit" },
  { record_id: "demo-invoice-200", source_type: "invoice", amount_cents: 10000, currency: "USD", booked_on: "2026-03-01", counterparty: "Northwind Supplies", reference: "INV-200", description: "Open supplier invoice", direction: "credit" },
]

export const previewReview: ReviewItem = {
  id: "preview-review",
  run_id: "preview-run",
  reason_code: "partial_or_amount_discrepancy",
  explanation: "The cash rows are 4000 cents and the invoice is 10000 cents. The integrity gate did not authorize the shortfall.",
  status: "OPEN",
  record_ids: ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
  candidate_record_ids: ["demo-invoice-200"],
  outstanding_cents: 6000,
  discrepancy_cents: 6000,
  verifier_verdict: "INSUFFICIENT_EVIDENCE",
  integrity_verdict: "REVIEW",
  evidence: { reference: "INV-200" },
  created_at: "2026-03-01T12:00:01Z",
}

export const previewAudit: AuditItem[] = previewSummary.recent_activity
