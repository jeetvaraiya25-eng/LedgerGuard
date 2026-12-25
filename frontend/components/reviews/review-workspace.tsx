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
import { formatCents, formatTimestamp } from "@/lib/formatters/money"
import { reviewCommentError, reviewLabel } from "@/lib/formatters/labels"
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
  const [selectedId, setSelectedId] = useState<string | null>(previewItems?.[0]?.id ?? null)
  const [comment, setComment] = useState("")
  const [action, setAction] = useState<(typeof actions)[number]["id"]>("reject")
  const [amounts, setAmounts] = useState("")
  const [result, setResult] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const enabled = !previewItems && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const resource = useResource(enabled, `reviews-${workspace.workspaceId}-${status}`, () => listReviews(workspace.token ?? "", workspace.workspaceId ?? "", status === "ALL" ? undefined : status))
  const items = previewItems?.filter((item) => status === "ALL" || item.status === status) ?? resource.data?.items ?? []
  const selected = items.find((item) => item.id === selectedId) ?? items[0] ?? null

  function resetDraft() {
    setComment("")
    setAmounts("")
    setAction("reject")
    setResult(null)
  }

  async function submit() {
    if (!selected || previewItems || !workspace.token) {
      setResult(previewItems ? "The preview does not submit a review." : "A session is required.")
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
        allocation = {
          allocation_record_ids: selected.record_ids,
          allocation_invoice_ids: selected.candidate_record_ids.length === selected.record_ids.length ? selected.candidate_record_ids : selected.record_ids.map(() => selected.candidate_record_ids[0] ?? selected.record_ids.at(-1) ?? ""),
          allocation_amounts: cents,
        }
      }
      const saved = await decideReview(workspace.token, selected.id, { action, comment: comment.trim(), ...allocation })
      resetDraft()
      setResult(`Decision saved · ${reviewLabel(saved.status)}`)
      resource.reload()
    } catch (error) {
      if (error instanceof ApiError && error.code === "conflict") {
        setResult("This review was already decided. Refresh the queue.")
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
          <button key={item} type="button" className={status === item ? "rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground" : "rounded-md border border-border px-3 py-1.5 text-sm"} aria-pressed={status === item} disabled={submitting} onClick={() => { if (status !== item) resetDraft(); setStatus(item) }}>
            {item === "ALL" ? "All" : reviewLabel(item)}
          </button>
        ))}
      </div>
      {result && <p role="status" className="bg-card border p-4 mb-4 text-sm">{result}</p>}
      {items.length === 0 ? <EmptyState title="No reviews in this filter" description="Try another status." /> : (
        <div className="grid gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <ul className="self-start overflow-hidden divide-y divide-border rounded-md border border-border bg-card">
            {items.map((item) => (
              <li key={item.id}>
                <button type="button" className="w-full px-3 py-3 text-left text-sm hover:bg-muted" aria-pressed={selected?.id === item.id} disabled={submitting} onClick={() => { if (selected?.id !== item.id) resetDraft(); setSelectedId(item.id) }}>
                  <span className="font-medium">{item.reason_code.replaceAll("_", " ")}</span>
                  <span className="mt-1 block text-muted-foreground">{formatTimestamp(item.created_at)}</span>
                  <span className="num mt-1 block">{formatCents(item.discrepancy_cents)}</span>
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <section className="rounded-md border border-border bg-card p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-semibold">{selected.reason_code.replaceAll("_", " ")}</h2>
                <StatusBadge tone={selected.status === "OPEN" ? "warning" : "neutral"}>{reviewLabel(selected.status)}</StatusBadge>
              </div>
              <p className="mt-3 text-sm leading-6">{selected.explanation}</p>
              <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
                <div><dt className="text-muted-foreground">Records</dt><dd>{selected.record_ids.join(", ")}</dd></div>
                <div><dt className="text-muted-foreground">Candidates</dt><dd>{selected.candidate_record_ids.join(", ") || "None stored"}</dd></div>
                <div><dt className="text-muted-foreground">Outstanding</dt><dd className="num">{formatCents(selected.outstanding_cents)}</dd></div>
                <div><dt className="text-muted-foreground">Discrepancy</dt><dd className="num">{formatCents(selected.discrepancy_cents)}</dd></div>
                <div><dt className="text-muted-foreground">Verifier</dt><dd>{selected.verifier_verdict ?? "Not recorded"}</dd></div>
                <div><dt className="text-muted-foreground">Integrity</dt><dd>{selected.integrity_verdict ?? "Not recorded"}</dd></div>
              </dl>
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
                <Button type="submit" disabled={submitting || selected.status !== "OPEN"}>Submit decision</Button>
              </form>
            </section>
          ) : null}
        </div>
      )}
    </div>
  )
  if (previewItems) return body
  return <DataState status={workspace.status === "loading" ? "loading" : resource.status} error={resource.error} onRetry={resource.reload}>{body}</DataState>
}
