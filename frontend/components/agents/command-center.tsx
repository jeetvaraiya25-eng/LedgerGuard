"use client"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { useResource } from "@/hooks/use-resource"
import { listEvents, listRuns } from "@/lib/api/finance"
import { formatCount, formatTimestamp } from "@/lib/formatters/money"
import { modeLabel } from "@/lib/formatters/labels"

const stages = [
  { name: "Deterministic matching", detail: "Rules run before any model call." },
  { name: "AI investigator", detail: "Proposes a link and must cite records. A proposal is not an allocation." },
  { name: "Financial tools", detail: "Read-only lookups inside the case." },
  { name: "AI verifier", detail: "A separate call. It does not inherit the investigator's prose as proof." },
  { name: "Integrity engine", detail: "Deterministic authorization. This is not another language model." },
  { name: "Human review", detail: "Unresolved and unsupported cases wait for a person." },
]

export function CommandCenter({ preview = false }: { preview?: boolean }) {
  const workspace = useWorkspace()
  const enabled = !preview && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const runs = useResource(enabled, workspace.workspaceId ?? "", () => listRuns(workspace.token ?? "", workspace.workspaceId ?? ""))
  const latest = runs.data?.items[0]
  const events = useResource(Boolean(latest && workspace.token), latest?.id ?? "none", () => listEvents(workspace.token ?? "", latest?.id ?? ""))
  const body = (
    <div>
      <PageHeading title="AI agents" description="The pipeline is matching, investigation, verification, and a separate integrity gate. Nothing on this page animates activity that was not stored." />
      <ol className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {stages.map((stage, index) => (
          <li key={stage.name} className="rounded-md border border-border bg-card p-4">
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Stage {index + 1}</p>
            <h2 className="mt-1 text-base font-semibold">{stage.name}</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">{stage.detail}</p>
          </li>
        ))}
      </ol>
      <section className="mt-4 rounded-md border border-border bg-card p-4">
        <h2 className="text-base font-semibold">Stored activity</h2>
        {preview ? (
          <p className="mt-2 text-sm leading-6 text-muted-foreground">The demonstration run used deterministic matching only. No model was called, so there is no investigator timeline to play.</p>
        ) : null}
        {!preview && latest ? (
          <p className="mt-2 text-sm">Latest run mode {modeLabel(latest.processing_mode)}. Reserved calls {formatCount(latest.model_calls_reserved)}. Completed calls {formatCount(latest.model_calls_completed)}. Cost is {latest.cost_known ? "known" : "unavailable"}.</p>
        ) : null}
        {!preview && !latest && runs.status === "ready" ? <p className="mt-2 text-sm text-muted-foreground">No run is stored, so no agent activity is shown.</p> : null}
        <ol className="mt-3 space-y-2">
          {(preview ? [] : (events.data?.items ?? [])).map((item) => (
            <li key={item.id} className="text-sm">
              <span className="font-medium">{item.event_type}</span>
              <span className="text-muted-foreground"> · {formatTimestamp(item.created_at)}</span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
  if (preview) return body
  return <DataState status={workspace.status === "loading" ? "loading" : runs.status} error={runs.error} onRetry={runs.reload}>{body}</DataState>
}
