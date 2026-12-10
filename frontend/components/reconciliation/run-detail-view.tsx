"use client"

import { useState } from "react"

import { BackLink, PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useResource } from "@/hooks/use-resource"
import { cancelRun, getRun, listDecisions, listEvents, listIntegrity, listInvestigations, listRecords } from "@/lib/api/finance"
import { formatCents, formatCount, formatTimestamp } from "@/lib/formatters/money"
import { lifecycleLabel, lifecycleTone, modeLabel, sourceLabel } from "@/lib/formatters/labels"
import { previewRecords, previewReview, previewRun } from "@/lib/fixtures/preview-data"
import type { Decision, ExecutionItem } from "@/types/finance"

const tabs = ["Overview", "Source records", "Decisions", "Investigations", "Integrity", "Reviews", "Timeline"] as const

function MoneyCell({ cents, currency }: { cents: number; currency?: string }) {
  return <span className="num">{formatCents(cents, currency ?? "USD")}</span>
}

export function RunDetailView({ runId, preview = false }: { runId: string; preview?: boolean }) {
  const workspace = useWorkspace()
  const [tab, setTab] = useState<(typeof tabs)[number]>("Overview")
  const [selected, setSelected] = useState<string | null>(preview ? "demo-bank-200" : null)
  const [notice, setNotice] = useState<string | null>(null)
  const hrefBase = preview ? "/dev/preview" : "/app"
  const enabled = !preview && Boolean(workspace.token)
  const runResource = useResource(enabled, runId, () => getRun(workspace.token ?? "", runId))
  const run = preview ? previewRun : runResource.data
  const records = useResource(Boolean(run && enabled), run?.dataset_id ?? "", () => listRecords(workspace.token ?? "", run?.dataset_id ?? ""))
  const decisions = useResource(Boolean(run && enabled), `d-${runId}`, () => listDecisions(workspace.token ?? "", runId))
  const investigations = useResource(Boolean(run && enabled && tab === "Investigations"), `i-${runId}`, () => listInvestigations(workspace.token ?? "", runId))
  const integrity = useResource(Boolean(run && enabled && tab === "Integrity"), `g-${runId}`, () => listIntegrity(workspace.token ?? "", runId))
  const events = useResource(Boolean(run && enabled && tab === "Timeline"), `e-${runId}`, () => listEvents(workspace.token ?? "", runId))
  const rows = preview ? previewRecords : (records.data?.items ?? [])
  const chosen = rows.find((row) => row.record_id === selected) ?? null

  async function cancel() {
    if (!workspace.token || preview) return
    try {
      const next = await cancelRun(workspace.token, runId)
      setNotice(lifecycleLabel(next.status))
      runResource.reload()
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Cancellation failed.")
    }
  }

  if (!preview && (runResource.status === "loading" || runResource.status === "error" || workspace.status === "loading")) {
    return <DataState status={runResource.status === "idle" ? "loading" : runResource.status} error={runResource.error} onRetry={runResource.reload}>{null}</DataState>
  }
  if (!run) return null

  return (
    <div>
      <BackLink href={`${hrefBase}/runs`}>Reconciliations</BackLink>
      <PageHeading
        title={preview ? "March demonstration" : "Reconciliation detail"}
        description={run.status === "COMPLETED_WITH_REVIEW" ? "This run finished with cases still in review. Those records are not reconciled." : "Financial results stay separate from the run lifecycle."}
        action={run.status === "QUEUED" || run.status === "PROCESSING" ? <Button type="button" variant="outline" onClick={() => void cancel()}>Cancel run</Button> : undefined}
      />
      <div className="mb-4 flex flex-wrap gap-2">
        <StatusBadge tone={lifecycleTone(run.status)}>{lifecycleLabel(run.status)}</StatusBadge>
        <StatusBadge tone="info">{modeLabel(run.processing_mode)}</StatusBadge>
        <span className="text-sm text-muted-foreground">Created {formatTimestamp(run.created_at)}</span>
      </div>
      {notice ? <p role="status" className="mb-3 text-sm">{notice}</p> : null}
      <div className="mb-4 flex gap-1 overflow-x-auto" role="tablist" aria-label="Run sections">
        {tabs.map((item) => (
          <button key={item} type="button" role="tab" aria-selected={tab === item} className={tab === item ? "rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground" : "rounded-md px-3 py-2 text-sm"} onClick={() => setTab(item)}>
            {item}
          </button>
        ))}
      </div>
      {tab === "Overview" ? (
        <div className="grid gap-3 md:grid-cols-3">
          <p className="rounded-md border border-border bg-card p-4 text-sm">Progress <span className="num">{run.progress_done}/{run.progress_total}</span></p>
          <p className="rounded-md border border-border bg-card p-4 text-sm">Reserved model calls <span className="num">{formatCount(run.model_calls_reserved)}</span>. Cost is {run.cost_known ? "known" : "unavailable"}.</p>
          <p className="rounded-md border border-border bg-card p-4 text-sm">Recovery count <span className="num">{formatCount(run.recovery_count)}</span>.</p>
          <p className="rounded-md border border-border bg-card p-4 text-sm md:col-span-3">Technical id <code className="text-xs">{run.id}</code></p>
        </div>
      ) : null}
      {tab === "Source records" || tab === "Decisions" ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="overflow-x-auto rounded-md border border-border bg-card">
            <table className="w-full min-w-[44rem] text-left text-sm">
              <caption className="sr-only">{tab}</caption>
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  {(tab === "Source records" ? ["Source", "Date", "Counterparty", "Reference", "Amount", "Direction"] : ["Records", "Disposition", "Authorization", "Outstanding", "Discrepancy"]).map((heading) => (
                    <th key={heading} className="px-3 py-2 font-medium">{heading}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tab === "Source records" ? rows.map((row) => (
                  <tr key={row.record_id} className="cursor-pointer border-b border-border" onClick={() => setSelected(row.record_id)}>
                    <td className="px-3 py-2">{sourceLabel(row.source_type)}</td>
                    <td className="px-3 py-2">{row.booked_on}</td>
                    <td className="max-w-36 truncate px-3 py-2">{row.counterparty}</td>
                    <td className="px-3 py-2">{row.reference}</td>
                    <td className="px-3 py-2"><MoneyCell cents={row.amount_cents} currency={row.currency} /></td>
                    <td className="px-3 py-2">{row.direction}</td>
                  </tr>
                )) : (preview ? [] : (decisions.data?.items ?? [])).map((item: Decision) => (
                  <tr key={item.id} className="border-b border-border">
                    <td className="px-3 py-2">{item.record_ids.join(", ")}</td>
                    <td className="px-3 py-2">{item.decision_key || item.rule_id || "Recorded"}</td>
                    <td className="px-3 py-2">{item.authorization_source ?? (item.auto_resolved ? "automatic" : "not authorized")}</td>
                    <td className="px-3 py-2"><MoneyCell cents={item.outstanding_cents} /></td>
                    <td className="px-3 py-2"><MoneyCell cents={item.discrepancy_cents} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {tab === "Decisions" && preview ? (
              <div className="space-y-3 p-4 text-sm">
                <p>Authorized allocation: demo-bank-100, demo-ledger-100, demo-invoice-100 at <MoneyCell cents={5000} />. Source: automatic.</p>
                <p>Proposed shortfall for INV-200 is not an authorized allocation. Invoice <MoneyCell cents={10000} />, cash rows <MoneyCell cents={4000} />.</p>
              </div>
            ) : null}
          </div>
          <aside className="rounded-md border border-border bg-card p-4 text-sm leading-6">
            <h2 className="font-semibold">Evidence</h2>
            {chosen ? (
              <>
                <p className="mt-2">{chosen.counterparty}</p>
                <p>{chosen.reference} · {sourceLabel(chosen.source_type)} · {chosen.direction}</p>
                <p><MoneyCell cents={chosen.amount_cents} currency={chosen.currency} /></p>
                <p className="text-muted-foreground">{chosen.description}</p>
                <p className="mt-2 text-xs">Record id {chosen.record_id}</p>
              </>
            ) : <p className="mt-2 text-muted-foreground">Select a source row.</p>}
            {preview && selected?.includes("200") ? (
              <p className="mt-3">Verifier: {previewReview.verifier_verdict}. Integrity: {previewReview.integrity_verdict}. The proposal is not authorized.</p>
            ) : null}
          </aside>
        </div>
      ) : null}
      {tab === "Investigations" ? <pre className="overflow-x-auto rounded-md border border-border bg-card p-4 text-xs">{JSON.stringify(preview ? [{ outcome: "human_review", verifier_verdict: "INSUFFICIENT_EVIDENCE" }] : (investigations.data?.items ?? []), null, 2)}</pre> : null}
      {tab === "Integrity" ? <pre className="overflow-x-auto rounded-md border border-border bg-card p-4 text-xs">{JSON.stringify(preview ? [{ verdict: "PASS", record_ids: ["demo-bank-100"] }, { verdict: "REVIEW", record_ids: ["demo-bank-200"] }] : (integrity.data?.items ?? []), null, 2)}</pre> : null}
      {tab === "Reviews" ? <p className="text-sm">Open reviews are listed in the review queue. This preview has one open shortfall.</p> : null}
      {tab === "Timeline" ? <Timeline items={preview ? [{ id: "1", sequence: 1, event_type: "worker_claimed", payload: {}, created_at: previewRun.started_at }, { id: "2", sequence: 2, event_type: "run_completed", payload: { status: "COMPLETED_WITH_REVIEW" }, created_at: previewRun.completed_at }] : (events.data?.items ?? [])} /> : null}
    </div>
  )
}

function Timeline({ items }: { items: ExecutionItem[] }) {
  if (items.length === 0) return <p className="text-sm text-muted-foreground">No execution events are stored for this run.</p>
  return (
    <ol className="space-y-3">
      {items.map((item) => (
        <li key={item.id} className="rounded-md border border-border bg-card px-4 py-3 text-sm">
          <p className="font-medium">{item.event_type}</p>
          <p className="text-muted-foreground">Sequence {item.sequence} · {formatTimestamp(item.created_at)}</p>
        </li>
      ))}
    </ol>
  )
}
