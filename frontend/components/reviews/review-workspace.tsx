"use client"

import { useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { EmptyState } from "@/components/shared/empty-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api/client"
import { decideReview, listReviews } from "@/lib/api/finance"
import { useResource } from "@/hooks/use-resource"
import { formatCents, formatKnownCents, formatTimestampPrecise } from "@/lib/formatters/money"
import { reviewCommentError, reviewLabel, sentenceLabel, verdictLabel } from "@/lib/formatters/labels"
import { approvalInvoiceIds } from "@/lib/reviews/allocation"
import type { ReviewItem } from "@/types/finance"

const actions = [
  { id: "approve", label: "Approve" },
  { id: "reject", label: "Reject" },
  { id: "needs_investigation", label: "Request investigation" },
  { id: "unresolved", label: "Leave unresolved" },
] as const

export function ReviewWorkspace({ previewItems }: { previewItems?: ReviewItem[] }) {
  const workspace = useWorkspace()
  const [status, setStatus] = useState("OPEN")
  const [scope, setScope] = useState("current")
  const [selectedId, setSelectedId] = useState<string | null>(previewItems?.[0]?.id ?? null)
  const [comment, setComment] = useState("")
  const [action, setAction] = useState<(typeof actions)[number]["id"] | null>(null)
  const [amounts, setAmounts] = useState("")
  const [result, setResult] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const enabled = !previewItems && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const resource = useResource(enabled, `reviews-${workspace.workspaceId}-${status}-${scope}`, () => listReviews(workspace.token ?? "", workspace.workspaceId ?? "", status === "ALL" || scope === "superseded" ? undefined : status, scope))
  const previewCurrency = workspace.workspaceCurrency ?? "USD"
  const items = previewItems?.map((item) => ({
    ...item,
    currency: previewCurrency,
    explanation: item.id === "preview-review"
      ? `The ${formatCents(4000, previewCurrency)} payment leaves ${formatCents(6000, previewCurrency)} unpaid on invoice INV-200. The integrity gate withheld approval.`
      : item.explanation,
  })).filter((item) => {
    if (scope === "superseded") return item.superseded === true
    if (item.superseded) return false
    return status === "ALL" || item.status === status
  }) ?? resource.data?.items ?? []
  const selected = items.find((item) => item.id === selectedId) ?? items[0] ?? null
  const readOnly = Boolean(selected && (selected.superseded || selected.actionable === false || selected.status !== "OPEN"))

  function resetDraft() {
    setComment("")
    setAmounts("")
    setAction(null)
    setResult(null)
  }

  async function submit() {
    if (!selected || previewItems || !workspace.token) {
      setResult(previewItems ? "The preview does not submit a review." : "A session is required.")
      return
    }
    if (selected.superseded || selected.actionable === false) {
      setResult(selected.superseded_reason ?? "This review is read-only.")
      return
    }
    if (!action) {
      setResult("Select a review action before submitting.")
      return
    }
    const commentError = reviewCommentError(comment)
    if (commentError) {
      setResult(commentError)
      return
    }
    setSubmitting(true)
    setResult(null)
    try {
      let allocation: { allocation_record_ids: string[]; allocation_invoice_ids: string[]; allocation_amounts: number[] } | undefined
      if (action === "approve") {
        const cents = amounts.split(",").map((part) => Number(part.trim()))
        if (cents.length !== selected.record_ids.length || cents.some((value) => !Number.isSafeInteger(value) || value <= 0)) {
          setResult("Enter one positive integer-cent amount per record, separated by commas.")
          setSubmitting(false)
          return
        }
        const invoiceIds = approvalInvoiceIds(selected.record_ids, selected.invoice_record_ids)
        if (!invoiceIds) {
          setResult("This case does not identify a single invoice, so it cannot be approved from this form.")
          setSubmitting(false)
          return
        }
        allocation = {
          allocation_record_ids: selected.record_ids,
          allocation_invoice_ids: invoiceIds,
          allocation_amounts: cents,
        }
      }
      const saved = await decideReview(workspace.token, selected.id, { action, comment: comment.trim(), ...allocation })
      resetDraft()
      setResult(`Decision saved · ${reviewLabel(saved.status)}`)
      resource.reload()
    } catch (error) {
      if (error instanceof ApiError && error.code === "conflict") {
        setResult(error.message)
      } else if (error instanceof ApiError && error.code === "integrity_rejected") {
        setResult(error.message)
      } else {
        setResult(error instanceof ApiError ? error.message : "The decision was not saved.")
      }
    } finally {
      setSubmitting(false)
    }
  }

  const body = (
    <div>
      <PageHeading title="Review queue" description="Approval does not send payment." />
      <div className="mb-4 flex flex-wrap gap-2">
        {["OPEN", "APPROVED", "REJECTED", "NEEDS_INVESTIGATION", "UNRESOLVED", "ALL"].map((item) => (
          <button key={item} type="button" className={scope === "current" && status === item ? "rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground" : "rounded-md border border-border px-3 py-1.5 text-sm"} aria-pressed={scope === "current" && status === item} disabled={submitting} onClick={() => { if (scope !== "current" || status !== item) resetDraft(); setScope("current"); setStatus(item) }}>
            {item === "ALL" ? "All" : reviewLabel(item)}
          </button>
        ))}
        <button type="button" className={scope === "superseded" ? "rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground" : "rounded-md border border-border px-3 py-1.5 text-sm"} aria-pressed={scope === "superseded"} disabled={submitting} onClick={() => { if (scope !== "superseded") resetDraft(); setScope("superseded") }}>
          Superseded
        </button>
      </div>
      {result && <p role="status" className="bg-card border p-4 mb-4 text-sm">{result}</p>}
      {items.length === 0 ? <EmptyState title="No reviews in this filter" description="Try another status." /> : (
        <div className="grid gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <ul className="self-start overflow-hidden divide-y divide-border rounded-md border border-border bg-card">
            {items.map((item) => (
              <li key={item.id}>
                <button type="button" className="w-full px-3 py-3 text-left text-sm hover:bg-muted" aria-pressed={selected?.id === item.id} disabled={submitting} onClick={() => { if (selected?.id !== item.id) resetDraft(); setSelectedId(item.id) }}>
                  <span className="font-medium">{item.reason_code.replaceAll("_", " ")}</span>
                  <span className="mt-1 block text-muted-foreground">{formatTimestampPrecise(item.created_at)}</span>
                  <span className="num mt-1 block">{formatCents(item.discrepancy_cents, item.currency ?? "USD")}</span>
                  {item.missing_evidence_cents != null ? <span className="num mt-1 block">Missing evidence {formatCents(item.missing_evidence_cents, item.currency ?? "USD")}</span> : null}
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <section className="rounded-md border border-border bg-card p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-semibold">{sentenceLabel(selected.reason_code)}</h2>
                <StatusBadge tone={selected.superseded ? "neutral" : selected.status === "OPEN" ? "warning" : "neutral"}>{selected.superseded ? "Superseded" : reviewLabel(selected.status)}</StatusBadge>
              </div>
              {selected.superseded ? <p className="mt-3 text-sm leading-6">{selected.superseded_reason ?? "This review belongs to an earlier reconciliation run and is read-only."}</p> : null}
              <p className="mt-3 text-sm leading-6">{selected.explanation}</p>
              <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
                <div><dt className="text-muted-foreground">Review ID</dt><dd><CopyValue value={selected.id} /></dd></div>
                <div><dt className="text-muted-foreground">Run ID</dt><dd><CopyValue value={selected.run_id} /></dd></div>
                <div><dt className="text-muted-foreground">Records</dt><dd>{selected.record_ids.join(", ")}</dd></div>
                <div><dt className="text-muted-foreground">Candidates</dt><dd>{selected.candidate_record_ids.join(", ") || "None stored"}</dd></div>
                <div><dt className="text-muted-foreground">Outstanding</dt><dd className="num">{formatKnownCents(selected.outstanding_cents, selected.outstanding_known ?? selected.outstanding_cents > 0, selected.currency ?? "USD")}</dd></div>
                <div><dt className="text-muted-foreground">Discrepancy</dt><dd className="num">{formatCents(selected.discrepancy_cents, selected.currency ?? "USD")}</dd></div>
                <div><dt className="text-muted-foreground">Observed shortfall</dt><dd className="num">{selected.observed_shortfall_cents == null ? "Unknown" : formatCents(selected.observed_shortfall_cents, selected.currency ?? "USD")}</dd></div>
                <div><dt className="text-muted-foreground">Missing evidence</dt><dd className="num">{selected.missing_evidence_cents == null ? "None" : formatCents(selected.missing_evidence_cents, selected.currency ?? "USD")}</dd></div>
                <div><dt className="text-muted-foreground">Unresolved exposure</dt><dd className="num">{selected.unresolved_exposure_known ? formatCents(selected.unresolved_exposure_cents ?? 0, selected.currency ?? "USD") : "Unknown"}</dd></div>
                <div><dt className="text-muted-foreground">Verifier</dt><dd>{selected.verifier_verdict ? verdictLabel(selected.verifier_verdict) : "Not required or not recorded"}</dd></div>
                <div><dt className="text-muted-foreground">Integrity</dt><dd>{selected.integrity_verdict ? verdictLabel(selected.integrity_verdict) : "Not applicable until a settlement is proposed"}</dd></div>
                <div><dt className="text-muted-foreground">Opened</dt><dd>{formatTimestampPrecise(selected.created_at)}</dd></div>
                {selected.decision_comment ? <div className="sm:col-span-2"><dt className="text-muted-foreground">Review comment</dt><dd>{selected.decision_comment}</dd></div> : null}
                {selected.decided_at ? <div><dt className="text-muted-foreground">Decided</dt><dd>{formatTimestampPrecise(selected.decided_at)}</dd></div> : null}
              </dl>
              {readOnly ? (
                selected.superseded ? null : <p className="mt-4 text-sm text-muted-foreground">This review is read-only.</p>
              ) : (
              <form className="mt-4 space-y-3" onSubmit={(event) => { event.preventDefault(); void submit() }}>
                <fieldset>
                  <legend className="text-sm font-medium">Decision</legend>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {actions.map((item) => (
                      <label key={item.id} className="flex items-center gap-2 text-sm">
                        <input type="radio" name="review-action" checked={action === item.id} onChange={() => setAction(item.id)} />
                        {item.label}
                      </label>
                    ))}
                  </div>
                </fieldset>
                {action === "approve" ? (
                  <>
                    <label className="block text-sm font-medium" htmlFor="review-amounts">Allocation cents, comma separated</label>
                    <input id="review-amounts" className="h-10 w-full rounded-md border border-input px-3 text-sm" value={amounts} onChange={(event) => setAmounts(event.target.value)} placeholder="4000, 4000, 4000" />
                  </>
                ) : null}
                <label className="block text-sm font-medium" htmlFor="review-comment">Comment</label>
                <textarea id="review-comment" className="min-h-24 w-full rounded-md border border-input p-3 text-sm" value={comment} onChange={(event) => setComment(event.target.value)} />
                <p className="text-sm text-muted-foreground">Approval cannot bypass a hard integrity failure. Use at least 12 characters.</p>
                <Button type="submit" disabled={submitting || selected.status !== "OPEN" || !action}>Submit decision</Button>
              </form>
              )}
            </section>
          ) : null}
        </div>
      )}
    </div>
  )
  if (previewItems) return body
  return <DataState status={workspace.status === "loading" ? "loading" : resource.status} error={resource.error} onRetry={resource.reload}>{body}</DataState>
}

function CopyValue({ value }: { value: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <code className="text-xs">{value}</code>
      <button type="button" className="text-xs underline" onClick={() => void navigator.clipboard.writeText(value)}>Copy</button>
    </span>
  )
}
