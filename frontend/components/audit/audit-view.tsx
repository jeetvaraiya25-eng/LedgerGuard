"use client"

import { useMemo, useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { EmptyState } from "@/components/shared/empty-state"
import { useResource } from "@/hooks/use-resource"
import { listAudit } from "@/lib/api/finance"
import { formatTimestamp } from "@/lib/formatters/money"
import { actorLabel, auditDescription } from "@/lib/formatters/labels"
import type { AuditItem } from "@/types/finance"

export function AuditView({ previewItems }: { previewItems?: AuditItem[] }) {
  const workspace = useWorkspace()
  const [query, setQuery] = useState("")
  const [actor, setActor] = useState("ALL")
  const [selected, setSelected] = useState<string | null>(null)
  const enabled = !previewItems && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const resource = useResource(enabled, workspace.workspaceId ?? "", () => listAudit(workspace.token ?? "", workspace.workspaceId ?? ""))
  const items = useMemo(() => {
    return (previewItems ?? resource.data?.items ?? []).filter((item) => {
      const text = `${item.event_type} ${auditDescription(item.event_type)}`.toLowerCase()
      const actorOk = actor === "ALL" || item.actor_type === actor
      return actorOk && text.includes(query.toLowerCase())
    })
  }, [previewItems, resource.data, query, actor])
  const current = items.find((item) => item.id === selected) ?? null
  const body = (
    <div>
      <PageHeading title="Audit logs" description="Application audit events are append-only. This screen has no edit or delete action. The log is not cryptographically tamper-proof." />
      <div className="mb-4 flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="audit-search">Search events</label>
        <input id="audit-search" className="h-10 rounded-md border border-input px-3 text-sm" placeholder="Search event" value={query} onChange={(event) => setQuery(event.target.value)} />
        <label className="sr-only" htmlFor="audit-actor">Actor</label>
        <select id="audit-actor" className="h-10 rounded-md border border-input px-2 text-sm" value={actor} onChange={(event) => setActor(event.target.value)}>
          <option value="ALL">All actors</option>
          <option value="user">Person</option>
          <option value="worker">Worker</option>
          <option value="system">System</option>
        </select>
      </div>
      {items.length === 0 ? <EmptyState title="No audit events match" description="A successful response with no rows is an empty log, not a failure." /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="overflow-x-auto rounded-md border border-border bg-card">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <caption className="sr-only">Audit events</caption>
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  {["When", "Event", "Actor", "Resource"].map((heading) => <th key={heading} className="px-3 py-2 font-medium">{heading}</th>)}
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} className="cursor-pointer border-b border-border" onClick={() => setSelected(item.id)}>
                    <td className="px-3 py-2">{formatTimestamp(item.created_at)}</td>
                    <td className="px-3 py-2">{auditDescription(item.event_type)} <span className="text-xs text-muted-foreground">{item.event_type}</span></td>
                    <td className="px-3 py-2">{actorLabel(item.actor_type)}</td>
                    <td className="px-3 py-2">{item.resource_type ?? "Run"}</td>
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
                <pre className="mt-3 overflow-x-auto text-xs">{JSON.stringify(current.metadata ?? {}, null, 2)}</pre>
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
