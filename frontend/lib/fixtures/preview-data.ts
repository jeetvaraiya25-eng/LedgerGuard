import { normalizeCurrency } from "@/lib/currency"
import { formatCents } from "@/lib/formatters/money"
import type { AuditItem, FinancialRecord, ReconciliationRun, ReviewItem, WorkspaceSummary } from "@/types/finance"

/** Synthetic six-row demonstration used only by the development preview. */

export const previewSummary: WorkspaceSummary = {
  workspace_id: "preview",
  dataset_count: 1,
  run_count: 1,
  record_count: 6,
  authorized_automatic: 1,
  human_authorized: 0,
  authorized_allocation_cents: 5000,
  pending_reviews: 1,
  outstanding_cents: 6000,
  outstanding_known: true,
  discrepancy_cents: 6000,
  discrepancy_count: 1,
  observed_shortfall_cents: 6000,
  unresolved_exposure_cents: 10000,
  unresolved_exposure_unknown: 0,
  amounts_available: true,
  currency: "USD",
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
  // Mirrors the wording and length of the backend's summary notes so the preview exercises real layouts.
  aggregate_notes: {
    balance_scope: "Balances use the latest completed run of each dataset. Reruns of the same dataset are not added again.",
    authorized_allocation_cents: "Invoice amounts authorized on each dataset's latest completed run, counted once.",
    outstanding_cents: "Confirmed unpaid invoice balances. Unresolved cases are not counted here.",
    discrepancy_cents: "Recorded amount differences on the latest completed runs. Not added to outstanding.",
    observed_shortfall_cents: "Payment differences measured from the source records.",
    unresolved_exposure_cents: "Money in cases still waiting for a decision, counted once per case.",
    unmatched_records: "Source records with no authorized match on their dataset's latest completed run.",
    pending_reviews: "Open reviews on the latest completed runs. Older open reviews stay in the review queue.",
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
  explanation: "The $40.00 payment leaves $60.00 unpaid on invoice INV-200. The integrity gate withheld approval.",
  status: "OPEN",
  record_ids: ["demo-bank-200", "demo-ledger-200", "demo-invoice-200"],
  candidate_record_ids: ["demo-invoice-200"],
  invoice_record_ids: ["demo-invoice-200"],
  outstanding_cents: 6000,
  outstanding_known: true,
  discrepancy_cents: 6000,
  observed_shortfall_cents: 6000,
  unresolved_exposure_cents: 10000,
  unresolved_exposure_known: true,
  verifier_verdict: "INSUFFICIENT_EVIDENCE",
  integrity_verdict: "REVIEW",
  evidence: { reference: "INV-200" },
  created_at: "2026-03-01T12:00:01Z",
  actionable: true,
  superseded: false,
}

export const previewSupersededReview: ReviewItem = {
  ...previewReview,
  id: "preview-review-historical",
  run_id: "preview-run-earlier",
  explanation: "This earlier review is preserved for inspection after a later completed run.",
  created_at: "2026-02-28T12:00:01Z",
  actionable: false,
  superseded: true,
  superseded_reason: "This review belongs to an earlier reconciliation run. A later completed run is now current, so this review is preserved for inspection and cannot authorize a settlement.",
}

const LARGE_TOTALS: Record<string, { authorized: number; outstanding: number; discrepancy: number; exposure: number }> = {
  USD: { authorized: 125000050, outstanding: 0, discrepancy: 27500, exposure: 125000050 },
  INR: { authorized: 35000400000, outstanding: 600000, discrepancy: 600000, exposure: 125000050 },
  EUR: { authorized: 125050, outstanding: 0, discrepancy: 125050, exposure: 125050 },
  GBP: { authorized: 980000075, outstanding: 125000, discrepancy: 450000, exposure: 980000075 },
  AED: { authorized: 125000050, outstanding: 27500, discrepancy: 27500, exposure: 600000 },
  SGD: { authorized: 125000050, outstanding: 27500, discrepancy: 0, exposure: 27500 },
  CAD: { authorized: 125000050, outstanding: 600000, discrepancy: 27500, exposure: 125000 },
  AUD: { authorized: 125000050, outstanding: 0, discrepancy: 600000, exposure: 27500 },
}

export function previewCurrencyCode(value: string | null | undefined): string {
  return normalizeCurrency(value) ?? "USD"
}

export function previewSummaryFor(currencyValue?: string | null, scale?: string | null): WorkspaceSummary {
  const currency = previewCurrencyCode(currencyValue)
  if (scale !== "large" && currency === "USD") return previewSummary
  const totals = scale === "large" ? LARGE_TOTALS[currency] : null
  return {
    ...previewSummary,
    currency,
    authorized_allocation_cents: totals?.authorized ?? previewSummary.authorized_allocation_cents,
    outstanding_cents: totals?.outstanding ?? previewSummary.outstanding_cents,
    outstanding_known: scale === "unknown" ? false : previewSummary.outstanding_known,
    discrepancy_cents: totals?.discrepancy ?? previewSummary.discrepancy_cents,
    observed_shortfall_cents: totals?.discrepancy ?? previewSummary.observed_shortfall_cents,
    unresolved_exposure_cents: totals?.exposure ?? previewSummary.unresolved_exposure_cents,
    amounts_available: scale !== "unavailable",
    aggregate_notes: previewSummary.aggregate_notes,
  }
}

export function previewRecordsFor(currencyValue?: string | null): FinancialRecord[] {
  const currency = previewCurrencyCode(currencyValue)
  return previewRecords.map((row) => ({ ...row, currency }))
}

export function previewReviewsFor(currencyValue?: string | null): ReviewItem[] {
  const currency = previewCurrencyCode(currencyValue)
  const explanation = `The ${formatCents(4000, currency)} payment leaves ${formatCents(6000, currency)} unpaid on invoice INV-200. The integrity gate withheld approval.`
  return [previewReview, previewSupersededReview].map((item) => ({
    ...item,
    currency,
    explanation: item.id === previewReview.id ? explanation : item.explanation,
  }))
}

export const previewAudit: AuditItem[] = previewSummary.recent_activity
