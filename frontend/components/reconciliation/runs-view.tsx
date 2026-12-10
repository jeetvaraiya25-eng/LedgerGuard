"use client"

import Link from "next/link"
import { useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { EmptyState } from "@/components/shared/empty-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { useResource } from "@/hooks/use-resource"
import { listDatasets, listRuns } from "@/lib/api/finance"
import { formatTimestamp } from "@/lib/formatters/money"
import { lifecycleLabel, lifecycleTone, modeLabel } from "@/lib/formatters/labels"
import type { ReconciliationRun } from "@/types/finance"

export function RunsView({ previewRuns }: { previewRuns?: ReconciliationRun[] }) {
  const workspace = useWorkspace()
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState("ALL")
  const hrefBase = workspace.mode === "preview" ? "/dev/preview" : "/app"
  const enabled = !previewRuns && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const runs = useResource(enabled, `runs-${workspace.workspaceId}`, () => listRuns(workspace.token ?? "", workspace.workspaceId ?? ""))
  const datasets = useResource(enabled, `datasets-${workspace.workspaceId}`, () => listDatasets(workspace.token ?? "", workspace.workspaceId ?? ""))
  const names = new Map((datasets.data?.items ?? []).map((item) => [item.id, item.name]))
  if (previewRuns?.[0]) {
    names.set(previewRuns[0].dataset_id, "March demonstration")
  }
  const items = (previewRuns ?? runs.data?.items ?? []).filter((run) => {
    const name = names.get(run.dataset_id) ?? ""
    const matchesQuery = name.toLowerCase().includes(query.toLowerCase())
    const matchesStatus = status === "ALL" || run.status === status
    return matchesQuery && matchesStatus
  })

  const body = (
    <div>
      <PageHeading title="Reconciliations" description="A completed run with open reviews is not fully reconciled. Lifecycle, processing mode, and financial disposition stay separate." />
      <div className="mb-4 flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="run-search">Search datasets</label>
        <input id="run-search" className="h-10 rounded-md border border-input px-3 text-sm" placeholder="Search dataset name" value={query} onChange={(event) => setQuery(event.target.value)} />
        <label className="sr-only" htmlFor="run-status">Status</label>
        <select id="run-status" className="h-10 rounded-md border border-input px-2 text-sm" value={status} onChange={(event) => setStatus(event.target.value)}>
          {["ALL", "QUEUED", "PROCESSING", "COMPLETED", "COMPLETED_WITH_REVIEW", "FAILED", "CANCELLED"].map((item) => (
            <option key={item} value={item}>{item === "ALL" ? "All states" : lifecycleLabel(item)}</option>
          ))}
        </select>
      </div>
      {items.length === 0 ? (
        <EmptyState title="No matching runs" description="Queue a reconciliation or clear the filters. An empty list after a successful request is not an error." />
      ) : (
        <div className="overflow-x-auto rounded-md border border-border bg-card">
          <table className="w-full min-w-[46rem] text-left text-sm">
            <caption className="sr-only">Reconciliation runs</caption>
            <thead>
              <tr className="border-b border-border text-muted-foreground">
                {["Dataset", "Created", "Lifecycle", "Mode", "Progress"].map((heading) => <th key={heading} className="px-3 py-2 font-medium">{heading}</th>)}
              </tr>
            </thead>
            <tbody>
              {items.map((run) => (
                <tr key={run.id} className="border-b border-border">
                  <td className="px-3 py-3">
                    <Link className="font-medium text-primary underline-offset-2 hover:underline" href={`${hrefBase}/runs/${run.id}`}>
                      {names.get(run.dataset_id) ?? "Dataset"}
                    </Link>
                    {run.status === "COMPLETED_WITH_REVIEW" ? <p className="text-xs text-muted-foreground">Unresolved cases remain</p> : null}
                  </td>
                  <td className="px-3 py-3">{formatTimestamp(run.created_at)}</td>
                  <td className="px-3 py-3"><StatusBadge tone={lifecycleTone(run.status)}>{lifecycleLabel(run.status)}</StatusBadge></td>
                  <td className="px-3 py-3">{modeLabel(run.processing_mode)}</td>
                  <td className="num px-3 py-3">{run.progress_done}/{run.progress_total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )

  if (previewRuns) return body
  return (
    <DataState status={workspace.status === "loading" ? "loading" : runs.status} error={runs.error} onRetry={runs.reload}>
      {body}
    </DataState>
  )
}
