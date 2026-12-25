"use client"

import { ListChecks, Search, Wrench, ScanSearch, ShieldCheck, Users } from "lucide-react"
import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { useResource } from "@/hooks/use-resource"
import { listEvents, listRuns } from "@/lib/api/finance"
import { formatCount, formatTimestamp } from "@/lib/formatters/money"
import { eventLabel, modeLabel } from "@/lib/formatters/labels"

const stages = [
  { icon: ListChecks, name: "Deterministic matching", detail: "Rules run before any model call." },
  { icon: Search, name: "AI investigator", detail: "Proposes matches with citations." },
  { icon: Wrench, name: "Financial tools", detail: "Read-only lookups inside the case." },
  { icon: ScanSearch, name: "AI verifier", detail: "Checks the source evidence independently." },
  { icon: ShieldCheck, name: "Integrity engine", detail: "Applies financial rules before approval." },
  { icon: Users, name: "Human review", detail: "Routes exceptions to a reviewer." },
]

export function CommandCenter({ preview = false }: { preview?: boolean }) {
  const workspace = useWorkspace()
  const enabled = !preview && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const runs = useResource(enabled, `runs-${workspace.workspaceId ?? ""}`, () => listRuns(workspace.token ?? "", workspace.workspaceId ?? ""))
  const latest = runs.data?.items[0]
  const events = useResource(Boolean(latest && workspace.token), `events-${latest?.id ?? "none"}`, () => listEvents(workspace.token ?? "", latest?.id ?? ""))
  const body = (
    <div>
      <PageHeading title="AI agents" />
      <ol className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {stages.map((stage, index) => (
          <li key={stage.name} className="rounded-md border border-border bg-card p-4">
            <p className="stage-icon text-xs font-mono text-muted-foreground"><stage.icon size={21} />0{index + 1}</p>
            <h2 className="mt-1 text-base font-semibold">{stage.name}</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">{stage.detail}</p>
          </li>
        ))}
      </ol>
      <section className="mt-4 rounded-md border border-border bg-card p-4">
        <h2 className="text-base font-semibold">Latest run</h2>
        {preview ? (
          <p className="mt-2 text-sm leading-6 text-muted-foreground">Rules only · No model calls</p>
        ) : null}
        {!preview && latest ? (
          <p className="mt-2 text-sm">{modeLabel(latest.processing_mode)} · {formatCount(latest.model_calls_completed)} of {formatCount(latest.model_calls_reserved)} calls completed · Cost {latest.cost_known ? "known" : "unavailable"}</p>
        ) : null}
        {!preview && !latest && runs.status === "ready" ? <p className="mt-2 text-sm text-muted-foreground">No runs yet.</p> : null}
        <DataState compact status={latest ? events.status : "ready"} error={events.error} onRetry={events.reload}>
        <ol className="mt-3 space-y-2">
          {(preview ? [] : (events.data?.items ?? [])).map((item) => (
            <li key={item.id} className="text-sm">
              <span className="font-medium">{eventLabel(item.event_type, item.payload)}</span>
              <span className="text-muted-foreground"> · {formatTimestamp(item.created_at)}</span>
            </li>
          ))}
        </ol>
        </DataState>
      </section>
    </div>
  )
  if (preview) return body
  return <DataState status={workspace.status === "loading" ? "loading" : runs.status} error={runs.error} onRetry={runs.reload}>{body}</DataState>
}
