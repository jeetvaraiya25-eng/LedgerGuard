"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"

import { useEffect, useRef, useState } from "react"

import { BackLink, PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useResource } from "@/hooks/use-resource"
import { ApiError } from "@/lib/api/client"
import { cancelRun, createRun, getRun, getRunNotice, listDecisions, listEvents, listIntegrity, listInvestigations, listRecords } from "@/lib/api/finance"
import { formatCents, formatCount, formatKnownCents, formatTimestampPrecise } from "@/lib/formatters/money"
import { eventLabel } from "@/lib/formatters/labels"
import { lifecycleLabel, lifecycleTone, modeLabel, sourceLabel } from "@/lib/formatters/labels"
import { previewRecordsFor, previewReview, previewRun } from "@/lib/fixtures/preview-data"
import type { Decision, ExecutionItem, ReconciliationRun } from "@/types/finance"

const tabs = ["Overview", "Source records", "Decisions", "Investigations", "Integrity", "Reviews", "Timeline"] as const

function MoneyCell({ cents, currency }: { cents: number; currency?: string }) {
  return <span className="num">{formatCents(cents, currency ?? "USD")}</span>
}

export function RunDetailView({ runId, preview = false }: { runId: string; preview?: boolean }) {
  const workspace = useWorkspace()
  const router = useRouter()
  const [tab, setTab] = useState<(typeof tabs)[number]>("Overview")
  const [selected, setSelected] = useState<string | null>(preview ? "demo-bank-200" : null)
  const [notice, setNotice] = useState<string | null>(null)
  const [freshNotices, setFreshNotices] = useState<string[]>([])
  const [confirmFresh, setConfirmFresh] = useState(false)
  const [starting, setStarting] = useState(false)
  const hrefBase = preview ? "/dev/preview" : "/app"
  const enabled = !preview && Boolean(workspace.token)
  const runResource = useResource(enabled, `run-${runId}`, () => getRun(workspace.token ?? "", runId))
  const [polled, setPolled] = useState<{ id: string; run: ReconciliationRun; notice: string | null } | null>(null)
  const polledRun = polled?.id === runId ? polled.run : null
  const resourceDone = runResource.data != null && runResource.data.status !== "QUEUED" && runResource.data.status !== "PROCESSING"
  const run = preview ? previewRun : (resourceDone ? runResource.data : (polledRun ?? runResource.data))
  const pollNotice = polled?.id === runId ? polled.notice : null
  const activeRun = run?.status === "QUEUED" || run?.status === "PROCESSING"
  const records = useResource(Boolean(run && enabled), `records-${run?.dataset_id ?? ""}`, () => listRecords(workspace.token ?? "", run?.dataset_id ?? ""))
  const decisions = useResource(enabled, `d-${runId}`, () => listDecisions(workspace.token ?? "", runId))
  const decisionsReload = useRef(decisions.reload)
  useEffect(() => {
    decisionsReload.current = decisions.reload
  })
  useEffect(() => {
    if (!enabled || !activeRun || !workspace.token) {
      return
    }
    let active = true
    const timer = window.setInterval(() => {
      void getRun(workspace.token ?? "", runId).then((next) => {
        if (!active) return
        setPolled({ id: runId, run: next, notice: null })
        if (next.status !== "QUEUED" && next.status !== "PROCESSING") {
          runResource.reload()
          decisionsReload.current()
        }
      }).catch(() => {
        if (active) {
          setPolled((current) => {
            const previous = current?.id === runId ? current.run : runResource.data
            if (!previous) return current
            return { id: runId, run: previous, notice: "The service did not answer. This run is not complete." }
          })
        }
      })
    }, 3000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [enabled, activeRun, runId, workspace.token, runResource])
  useEffect(() => {
    if (!enabled || !run || activeRun) {
      return
    }
    decisionsReload.current()
  }, [enabled, activeRun, run, runId, run?.status])
  const investigations = useResource(Boolean(run && enabled && tab === "Investigations"), `i-${runId}`, () => listInvestigations(workspace.token ?? "", runId))
  const integrity = useResource(Boolean(run && enabled && tab === "Integrity"), `g-${runId}`, () => listIntegrity(workspace.token ?? "", runId))
  const events = useResource(Boolean(run && enabled && tab === "Timeline"), `e-${runId}`, () => listEvents(workspace.token ?? "", runId))
  const previewCurrency = workspace.workspaceCurrency ?? "USD"
  const rows = preview ? previewRecordsFor(previewCurrency) : (records.data?.items ?? [])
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

  async function startFreshRun() {
    if (!workspace.token || preview || !run) return
    setStarting(true)
    try {
      const noticePayload = await getRunNotice(workspace.token, run.dataset_id)
      if (noticePayload.requires_fresh_reconciliation_confirmation && !confirmFresh) {
        setFreshNotices(noticePayload.notices)
        setNotice("Confirm that this is a fresh reconciliation before queueing the run.")
        return
      }
      const next = await createRun(
        workspace.token,
        run.dataset_id,
        run.model_calls_limit,
        crypto.randomUUID(),
        noticePayload.requires_fresh_reconciliation_confirmation,
      )
      router.push(`${hrefBase}/runs/${next.id}`)
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && workspace.token && run) {
        try {
          const latest = await getRunNotice(workspace.token, run.dataset_id)
          if (latest.requires_fresh_reconciliation_confirmation) {
            setFreshNotices(latest.notices)
            setConfirmFresh(false)
            setNotice("Confirm that this is a fresh reconciliation before queueing the run.")
            return
          }
        } catch {
          setNotice(error.message)
          return
        }
      }
      setNotice(error instanceof Error ? error.message : "The run was not queued.")
    } finally {
      setStarting(false)
    }
  }

  if (!preview && (runResource.status === "loading" || runResource.status === "error" || workspace.status === "loading")) {
    return <DataState status={runResource.status === "idle" ? "loading" : runResource.status} error={runResource.error} onRetry={runResource.reload}>{null}</DataState>
  }
  if (!run) return null
  const activeResource = {
    "Source records": records, Decisions: decisions, Investigations: investigations,
    Integrity: integrity, Timeline: events, Reviews: null, Overview: null,
  }[tab]

  return (
    <div>
      <BackLink href={`${hrefBase}/runs`}>Reconciliations</BackLink>
      <PageHeading
        title={preview ? "March demonstration" : "Reconciliation detail"}
        description={run.status === "COMPLETED_WITH_REVIEW" ? "Cases in review are unreconciled." : undefined}
        action={run.status === "QUEUED" || run.status === "PROCESSING" ? <Button type="button" variant="outline" onClick={() => void cancel()}>Cancel run</Button> : !preview && ["COMPLETED", "COMPLETED_WITH_REVIEW", "FAILED", "CANCELLED"].includes(run.status) ? <Button type="button" variant="outline" disabled={starting || (freshNotices.length > 0 && !confirmFresh)} onClick={() => void startFreshRun()}>Start fresh reconciliation</Button> : undefined}
      />
      {freshNotices.length > 0 ? (
        <div className="mb-4 space-y-2 rounded-md border border-border bg-card p-3 text-sm leading-6">
          {freshNotices.map((item) => <p key={item}>{item}</p>)}
          <label className="flex items-start gap-2">
            <input type="checkbox" checked={confirmFresh} onChange={(event) => setConfirmFresh(event.target.checked)} />
            <span>I understand this is a fresh reconciliation and previous authorizations will not be carried forward.</span>
          </label>
        </div>
      ) : null}
      <div className="mb-4 flex flex-wrap gap-2">
        <StatusBadge tone={lifecycleTone(run.status)}>{lifecycleLabel(run.status)}</StatusBadge>
        <StatusBadge tone="info">{modeLabel(run.processing_mode)}</StatusBadge>
        {run.error_category === "budget_exhausted" && <p role="status">AI budget reached. Check the review queue for unresolved records.</p>}
        {(run.status === "QUEUED" || run.status === "PROCESSING") && (
          <p role="status" className="text-sm text-muted-foreground">
            This run is still {run.status === "QUEUED" ? "queued" : "processing"}. It is not complete. If the service slept, processing resumes from the stored job.
          </p>
        )}
        <span className="text-sm text-muted-foreground">Created {formatTimestampPrecise(run.created_at)}</span>
      </div>
      {notice ? <p role="status" className="mb-3 text-sm">{notice}</p> : null}
      {pollNotice ? <p role="status" className="mb-3 text-sm">{pollNotice}</p> : null}
      <div className="mb-4 flex gap-1 overflow-x-auto" role="tablist" aria-label="Run sections">
        {tabs.map((item) => (
          <button key={item} type="button" role="tab" aria-selected={tab === item} className={tab === item ? "rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground" : "rounded-md px-3 py-2 text-sm"} onClick={() => setTab(item)}>
            {item}
          </button>
        ))}
      </div>
      <DataState compact status={preview || !activeResource ? "ready" : activeResource.status} error={activeResource?.error} onRetry={activeResource?.reload}>
        {tab === "Overview" ? (
          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-md border bg-card p-4 text-sm">Progress
              <p className="text-2xl mt-2">{run.progress_done}/{run.progress_total}</p>
              {run.progress_total > 0 && <progress aria-label="Run progress" className="w-full" value={run.progress_done} max={run.progress_total} />}
            </div>
            <p className="rounded-md border border-border bg-card p-4 text-sm">Reserved calls <span className="block text-2xl mt-2">{formatCount(run.model_calls_reserved)}</span> Cost {run.cost_known ? "known" : "unavailable"}</p>
            <p className="rounded-md border border-border bg-card p-4 text-sm">Recoveries <span className="block text-2xl mt-2">{formatCount(run.recovery_count)}</span></p>
            <p className="rounded-md border border-border bg-card p-4 text-sm md:col-span-3">Run ID <CopyValue value={run.id} /></p>
            <p className="rounded-md border border-border bg-card p-4 text-sm md:col-span-3">Dataset ID <CopyValue value={run.dataset_id} /></p>
            <p className="rounded-md border border-border bg-card p-4 text-sm md:col-span-3">Workspace ID <CopyValue value={run.workspace_id} /></p>
            {run.started_at ? <p className="rounded-md border border-border bg-card p-4 text-sm">Started {formatTimestampPrecise(run.started_at)}</p> : null}
            {run.completed_at ? <p className="rounded-md border border-border bg-card p-4 text-sm">Completed {formatTimestampPrecise(run.completed_at)}</p> : null}
          </div>
        ) : null}
        {tab === "Source records" || tab === "Decisions" ? (
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
            <div className="overflow-x-auto rounded-md border border-border bg-card">
              <table className="ledger-table w-full min-w-[44rem] text-left text-sm">
                <caption className="sr-only">{tab}</caption>
                <thead>
                  <tr className="border-b border-border text-muted-foreground">
                    {(tab === "Source records" ? ["Source", "Date", "Counterparty", "Reference", "Amount", "Direction"] : ["Records", "Disposition", "Rule", "Authorization", "Outstanding", "Discrepancy", "Unresolved exposure"]).map((heading) => (
                      <th key={heading} className="px-3 py-2 font-medium">{heading}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {tab === "Source records" ? rows.map((row) => (
                    <tr key={row.record_id} className="cursor-pointer border-b border-border" data-selected={chosen?.record_id === row.record_id} onClick={() => setSelected(row.record_id)}>
                      <td data-label="Source" className="px-3 py-2"><button type="button" aria-pressed={chosen?.record_id === row.record_id} className="font-medium underline-offset-4 hover:underline">{sourceLabel(row.source_type)}</button></td>
                      <td data-label="Date" className="px-3 py-2">{row.booked_on}</td>
                      <td data-label="Counterparty" className="max-w-36 truncate px-3 py-2">{row.counterparty}</td>
                      <td data-label="Reference" className="px-3 py-2">{row.reference}</td>
                      <td data-label="Amount" className="px-3 py-2"><MoneyCell cents={row.amount_cents} currency={row.currency} /></td>
                      <td data-label="Direction" className="px-3 py-2">{row.direction}</td>
                    </tr>
                  )) : (preview ? [] : (decisions.data?.items ?? [])).map((item: Decision) => (
                    <tr key={item.id} className="border-b border-border">
                      <td data-label="Records" className="px-3 py-2">{item.record_ids.join(", ")}</td>
                      <td data-label="Disposition" className="px-3 py-2">{item.decision_key || "Recorded"}</td>
                      <td data-label="Rule" className="px-3 py-2">{item.rule_id || "Not recorded"}</td>
                      <td data-label="Authorization" className="px-3 py-2">{item.authorization_source ?? (item.auto_resolved ? "automatic" : "not authorized")}</td>
                      <td data-label="Outstanding" className="px-3 py-2">{formatKnownCents(item.outstanding_cents, item.outstanding_known ?? item.auto_resolved, item.currency ?? "USD")}</td>
                      <td data-label="Discrepancy" className="px-3 py-2">
                        <MoneyCell cents={item.discrepancy_cents} currency={item.currency ?? "USD"} />
                        {item.observed_shortfall_cents != null && item.observed_shortfall_cents !== item.discrepancy_cents
                          ? <span className="block text-muted-foreground">Observed {formatCents(item.observed_shortfall_cents, item.currency ?? "USD")}</span>
                          : null}
                      </td>
                      <td data-label="Unresolved exposure" className="px-3 py-2">{item.unresolved_exposure_known ? <MoneyCell cents={item.unresolved_exposure_cents ?? 0} currency={item.currency ?? "USD"} /> : "Unknown"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {tab === "Decisions" && preview ? (
                <div className="space-y-3 p-4 text-sm">
                  <p>Authorized allocation: demo-bank-100, demo-ledger-100, demo-invoice-100 at <MoneyCell cents={5000} currency={previewCurrency} />. Source: automatic.</p>
                  <p>Proposed shortfall for INV-200 is not an authorized allocation. Invoice <MoneyCell cents={10000} currency={previewCurrency} />, cash rows <MoneyCell cents={4000} currency={previewCurrency} />.</p>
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
        {tab === "Investigations" && (
          <ResultList items={preview ? [{ outcome: "human_review", verifier_verdict: "INSUFFICIENT_EVIDENCE" }] : investigations.data?.items ?? []} />
        )}
        {tab === "Integrity" && (
          (preview ? true : (integrity.data?.items.length ?? 0) > 0) ? (
            <ResultList items={preview ? [{ verdict: "PASS", record_ids: ["demo-bank-100"] }, { verdict: "REVIEW", record_ids: ["demo-bank-200"] }] : integrity.data?.items ?? []} />
          ) : <p className="text-sm text-muted-foreground">No integrity verdict was recorded. Authorization checks apply to proposed settlements. Escalated cases stay unauthorized until a person proposes an allocation.</p>
        )}
        {tab === "Reviews" ? <p className="text-sm"><Link href={`${hrefBase}/reviews`} className="underline">Open review queue →</Link></p> : null}
        {tab === "Timeline" ? <Timeline items={preview ? [{ id: "1", sequence: 1, event_type: "worker_claimed", payload: {}, created_at: previewRun.started_at }, { id: "2", sequence: 2, event_type: "run_completed", payload: { status: "COMPLETED_WITH_REVIEW" }, created_at: previewRun.completed_at }] : (events.data?.items ?? [])} /> : null}
      </DataState>
    </div>
  )
}

type Result = { verdict: string; record_ids: string[]; failed_checks?: string[] } | { outcome: string; verifier_verdict: string | null }

function ResultList({ items }: { items: Result[] }) {
  if (!items.length) return <p className="text-sm text-muted-foreground">No results recorded.</p>
  return (
    <div className="space-y-3">
      {items.map((item, index) => (
        <details key={index} className="bg-card border p-4 text-sm">
          <summary>
            {"verdict" in item ? (
              <><strong>{item.verdict}</strong> · {item.record_ids.join(", ")} {item.failed_checks?.join(", ")}</>
            ) : (
              <><strong>{item.outcome.replaceAll("_", " ")}</strong> · Verifier {item.verifier_verdict?.replaceAll("_", " ") ?? "not required or not recorded"}</>
            )}
          </summary>
          <pre className="mt-4 overflow-x-auto text-xs">{JSON.stringify(item, null, 2)}</pre>
        </details>
      ))}
    </div>
  )
}

function CopyValue({ value }: { value: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <code className="text-xs">{value}</code>
      <button type="button" className="text-xs underline" onClick={() => void navigator.clipboard.writeText(value)}>Copy</button>
    </span>
  )
}

function Timeline({ items }: { items: ExecutionItem[] }) {
  if (items.length === 0) return <p className="text-sm text-muted-foreground">No execution events yet.</p>
  return (
    <ol className="space-y-3">
      {items.map((item) => (
        <li key={item.id} className="rounded-md border border-border bg-card px-4 py-3 text-sm">
          <p className="font-medium">{eventLabel(item.event_type, item.payload)}</p>
          <p className="text-muted-foreground">Sequence {item.sequence} · {formatTimestampPrecise(item.created_at)}</p>
        </li>
      ))}
    </ol>
  )
}
