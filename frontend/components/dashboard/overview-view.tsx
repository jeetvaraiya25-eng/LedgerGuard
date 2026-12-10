"use client"

import Link from "next/link"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { EmptyState } from "@/components/shared/empty-state"
import { StatusBadge } from "@/components/shared/status-badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useResource } from "@/hooks/use-resource"
import { getSummary } from "@/lib/api/finance"
import { formatCents, formatCount } from "@/lib/formatters/money"
import { auditDescription, modeLabel } from "@/lib/formatters/labels"
import { formatTimestamp } from "@/lib/formatters/money"
import type { WorkspaceSummary } from "@/types/finance"

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="num text-2xl font-semibold tracking-tight">{value}</p>
        <p className="mt-2 text-sm leading-5 text-muted-foreground">{note}</p>
      </CardContent>
    </Card>
  )
}

function OutcomeBar({ summary }: { summary: WorkspaceSummary }) {
  const parts = [
    { label: "Automatic", value: summary.authorized_automatic, className: "bg-[#059669]" },
    { label: "Human", value: summary.human_authorized, className: "bg-[#2563EB]" },
    { label: "In review", value: summary.pending_reviews, className: "bg-[#D97706]" },
    { label: "Unmatched records", value: summary.unmatched_records, className: "bg-[#DC2626]" },
  ]
  const total = parts.reduce((sum, part) => sum + part.value, 0)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Current outcome mix</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-sm leading-6 text-muted-foreground">
          Counts from the latest summary. This is not a historical trend.
        </p>
        {total === 0 ? (
          <p className="mt-4 text-sm">No outcomes are stored yet.</p>
        ) : (
          <div className="mt-4" role="img" aria-label={parts.map((part) => `${part.label} ${part.value}`).join(", ")}>
            <div className="flex h-3 overflow-hidden rounded-sm bg-muted">
              {parts.map((part) => (
                <div key={part.label} className={part.className} style={{ width: `${(part.value / total) * 100}%` }} />
              ))}
            </div>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {parts.map((part) => (
                <li key={part.label} className="flex items-center justify-between gap-3 text-sm">
                  <span className="flex items-center gap-2">
                    <span className={`size-2.5 ${part.className}`} aria-hidden="true" />
                    {part.label}
                  </span>
                  <span className="num">{formatCount(part.value)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function OverviewBody({ summary, hrefBase }: { summary: WorkspaceSummary; hrefBase: string }) {
  const empty = summary.dataset_count === 0 && summary.run_count === 0
  return (
    <div>
      <PageHeading
        title="Overview"
        description="Workspace totals from the summary API. Outstanding and discrepancy amounts come from stored decisions, not from adding bank, ledger, and invoice rows."
        action={<Link href={`${hrefBase}/new`} className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground">New reconciliation</Link>}
      />
      {empty ? (
        <EmptyState
          title="This workspace has no financial records"
          description="Create the synthetic demonstration or upload CSV or JSON files. Empty totals below are a real empty result."
          action={<Link href={`${hrefBase}/new`} className="text-sm font-medium text-primary underline">Start a demonstration</Link>}
        />
      ) : null}
      <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <Metric label="Financial records" value={formatCount(summary.record_count)} note="Stored source rows in this workspace." />
        <Metric label="Automatic authorizations" value={formatCount(summary.authorized_automatic)} note="Decisions the integrity gate accepted." />
        <Metric label="Human authorizations" value={formatCount(summary.human_authorized)} note="Internal decisions recorded by a reviewer." />
        <Metric label="Pending reviews" value={formatCount(summary.pending_reviews)} note="Open items that are not reconciled." />
        <Metric label="Outstanding" value={formatCents(summary.outstanding_cents)} note={summary.aggregate_notes.outstanding_cents ?? "Sum of decision outstanding cents."} />
        <Metric label="Discrepancies" value={formatCents(summary.discrepancy_cents)} note={`${formatCount(summary.discrepancy_count)} decisions with a discrepancy.`} />
        <Metric label="Duplicate exceptions" value={formatCount(summary.duplicate_exceptions)} note="Decisions that list duplicate record ids." />
        <Metric label="Unmatched records" value={formatCount(summary.unmatched_records)} note="Source ids with no authorized allocation." />
      </div>
      <div className="mt-4 grid gap-3 lg:grid-cols-[1.2fr_0.8fr]">
        <Card>
          <CardHeader>
            <CardTitle>Processing and recovery</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm leading-6">
            <p>Latest processing mode: <StatusBadge tone="info">{modeLabel(summary.processing_mode)}</StatusBadge></p>
            <p>Model calls reserved {formatCount(summary.model_usage.reserved)}, completed {formatCount(summary.model_usage.completed)}.</p>
            <p>Tokens in {formatCount(summary.model_usage.input_tokens)}, out {formatCount(summary.model_usage.output_tokens)}. Cost is {summary.model_usage.cost_known ? "known" : "unavailable"}.</p>
            <p>Recovery events recorded on runs: {formatCount(summary.recovery_events)}.</p>
          </CardContent>
        </Card>
        <OutcomeBar summary={summary} />
      </div>
      <Card className="mt-4">
        <CardHeader>
          <CardTitle>Recent audit activity</CardTitle>
        </CardHeader>
        <CardContent>
          {summary.recent_activity.length === 0 ? (
            <p className="text-sm text-muted-foreground">No audit events yet.</p>
          ) : (
            <ul className="divide-y divide-border">
              {summary.recent_activity.map((item) => (
                <li key={item.id} className="flex flex-col gap-1 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
                  <span>{auditDescription(item.event_type)}</span>
                  <span className="text-muted-foreground">{formatTimestamp(item.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

export function OverviewView({ previewSummary }: { previewSummary?: WorkspaceSummary }) {
  const workspace = useWorkspace()
  const hrefBase = workspace.mode === "preview" ? "/dev/preview" : "/app"
  const enabled = !previewSummary && workspace.status === "ready" && Boolean(workspace.token && workspace.workspaceId)
  const resource = useResource(
    enabled,
    workspace.workspaceId ?? "none",
    () => getSummary(workspace.token ?? "", workspace.workspaceId ?? ""),
  )
  if (previewSummary) {
    return <OverviewBody summary={previewSummary} hrefBase={hrefBase} />
  }
  if (workspace.status === "empty") {
    return (
      <div>
        <PageHeading title="Overview" description="Create a workspace before loading financial records." />
        <EmptyState title="No workspace yet" description="Settings can create a workspace for this account." action={<Link href="/app/settings" className="text-sm font-medium text-primary underline">Open settings</Link>} />
      </div>
    )
  }
  if (workspace.status === "error" || workspace.status === "unconfigured") {
    return <DataState status="error" error={{ message: workspace.error ?? "The workspace is unavailable." }} onRetry={workspace.refresh}>{null}</DataState>
  }
  return (
    <DataState status={workspace.status === "loading" ? "loading" : resource.status} error={resource.error} onRetry={resource.reload}>
      {resource.data ? <OverviewBody summary={resource.data} hrefBase={hrefBase} /> : null}
    </DataState>
  )
}
