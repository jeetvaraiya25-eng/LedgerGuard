"use client"

import { useMemo, useState } from "react"

import { DashboardSelect } from "@/components/shared/dashboard-select"
import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { EmptyState } from "@/components/shared/empty-state"
import { useResource } from "@/hooks/use-resource"
import { listAudit } from "@/lib/api/finance"
import { formatTimestampPrecise } from "@/lib/formatters/money"
import { actorLabel, auditDescription } from "@/lib/formatters/labels"
import type { AuditItem } from "@/types/finance"

export function AuditView({ previewItems }: { previewItems?: AuditItem[] }) {
  const workspace = useWorkspace()
  const [query, setQuery] = useState("")
  const [actor, setActor] = useState("ALL")
  const [selected, setSelected] = useState<string | null>(null)
  const enabled = !previewItems && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const resource = useResource(enabled, `audit-${workspace.workspaceId ?? ""}`, () => listAudit(workspace.token ?? "", workspace.workspaceId ?? ""))
  const items = useMemo(() => {
    return (previewItems ?? resource.data?.items ?? []).filter((item) => {
      const text = `${item.event_type} ${auditDescription(item.event_type)}`.toLowerCase()
      const actorOk = actor === "ALL" || item.actor_type === actor
      return actorOk && text.includes(query.toLowerCase())
    })
  }, [previewItems, resource.data, query, actor])
  const current = items.find((item) => item.id === selected) ?? items[0] ?? null
  const body = (
    <div>
      <PageHeading title="Audit logs" />
      <div className="mb-4 flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="audit-search">Search events</label>
        <input id="audit-search" className="h-10 rounded-md border border-input px-3 text-sm" placeholder="Search event" value={query} onChange={(event) => setQuery(event.target.value)} />
        <label className="sr-only" htmlFor="audit-actor">Actor</label>
        <DashboardSelect
          id="audit-actor"
          value={actor}
          onChange={setActor}
          options={[["ALL", "All actors"], ["user", "Person"], ["worker", "Worker"], ["system", "System"]]}
        />
      </div>
      {items.length === 0 ? <EmptyState title="No audit events match" description="Try another search or actor." /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="overflow-x-auto rounded-md border border-border bg-card">
            <table className="ledger-table w-full min-w-[40rem] text-left text-sm">
              <caption className="sr-only">Audit events</caption>
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  {["When", "Event", "Actor", "Resource"].map((heading) => <th key={heading} className="px-3 py-2 font-medium">{heading}</th>)}
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} className="cursor-pointer border-b border-border" data-selected={current?.id === item.id} onClick={() => setSelected(item.id)}>
                    <td data-label="When" className="px-3 py-2"><button type="button" aria-pressed={current?.id === item.id} className="font-medium underline-offset-4 hover:underline">{formatTimestampPrecise(item.created_at)}</button></td>
                    <td data-label="Event" className="px-3 py-2">{auditDescription(item.event_type)} </td>
                    <td data-label="Actor" className="px-3 py-2">{actorLabel(item.actor_type)}</td>
                    <td data-label="Resource" className="px-3 py-2">{item.resource_type ?? "Run"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <aside className="rounded-md border border-border bg-card p-4 text-sm">
            <h2 className="font-semibold">Event detail</h2>
            {current ? (
              <>
                <p className="mt-2">{auditDescription(current.event_type)}</p>
                <p className="text-xs text-muted-foreground">{current.event_type}</p>
                <p className="mt-2">Actor {actorLabel(current.actor_type)}</p>
                <p className="mt-2">When {formatTimestampPrecise(current.created_at)}</p>
                <p className="mt-2">Resource {current.resource_type ?? "Run"} {current.resource_id ? <CopyValue value={current.resource_id} /> : "ID not recorded"}</p>
                {current.run_id ? <p className="mt-2">Run <CopyValue value={current.run_id} /></p> : null}
                <details className="mt-3"><summary>Metadata</summary><pre className="mt-3 overflow-x-auto text-xs">{JSON.stringify(current.metadata ?? {}, null, 2)}</pre></details>
              </>
            ) : <p className="mt-2 text-muted-foreground">Select an event.</p>}
          </aside>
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
