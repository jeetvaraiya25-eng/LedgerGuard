"use client"

import { WorkspaceTour } from "@/components/layout/workspace-tour"

import { ArrowUpRight, Plus, Files, Copy, Unlink, ClipboardList } from "lucide-react"
import { useState } from "react"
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

function formatBalance(cents: number | null | undefined, available: boolean | undefined, currency?: string | null): string {
  if (available === false || typeof cents !== "number") {
    return "Unavailable"
  }
  return formatCents(cents, currency ?? "USD")
}
import { auditDescription, modeLabel } from "@/lib/formatters/labels"
import { formatTimestamp } from "@/lib/formatters/money"
import type { WorkspaceSummary } from "@/types/finance"

function CalculationNote({ note }: { note?: string }) {
  if (!note) return null
  return <details><summary>Calculation</summary>{note}</details>
}

function OverviewBody({ summary, hrefBase }: { summary: WorkspaceSummary; hrefBase: string }) {
  const [focus, setFocus] = useState<number | null>(null)
  if (summary.dataset_count === 0 && summary.run_count === 0 && !summary.pending_reviews && !summary.recent_activity?.length) {
    return (
      <div>
        <PageHeading title="Overview" />
        <section className="first-run">
          <div>
            <h2>Reconcile your first set of records</h2>
            <p>Compare bank statements, ledger entries and invoices from CSV or JSON files.</p>
            <Link href={hrefBase + "/new"} className="bg-primary text-primary-foreground">
              New reconciliation <ArrowUpRight size={17} aria-hidden="true" />
            </Link>
            <WorkspaceTour base={hrefBase} />
          </div>
          <div className="source-stack" aria-hidden="true">
            <Files size={26} /> Bank statement
          </div>
        </section>
      </div>
    )
  }
  const usage = summary.model_usage
  const outcomes = [
    { label: "Automatic", value: summary.authorized_automatic, color: "var(--automatic)" },
    { label: "Reviewer approved", value: summary.human_authorized, color: "var(--approved)" },
    { label: "Pending review", value: summary.pending_reviews, color: "var(--pending)" },
  ]
  const total = outcomes.reduce((sum, part) => sum + part.value, 0)
  const shares = outcomes.map(part => total ? part.value / total * 100 : 0)
  // Allocate a 244° sweep, leaving room for both round caps at each break.
  const active = shares.filter(Boolean).length
  const sweep = 244 - Math.max(0, active - 1) * 12
  const segments = shares.map((share, index) => {
    const prior = shares.slice(0, index)
    const start = 148 + prior.filter(Boolean).length * 12 + prior.reduce((a, b) => a + b, 0) * sweep / 100
    const span = share * sweep / 100
    const point = (degrees: number) => {
      const angle = degrees * Math.PI / 180
      return `${60 + 54 * Math.cos(angle)} ${60 + 54 * Math.sin(angle)}`
    }
    return { index, share, path: `M${point(start)} A54 54 0 ${span > 180 ? 1 : 0} 1 ${point(start + span)}` }
  })
  const percentage = (share: number) => !total ? "—" : share > 0 && share < 0.1 ? "<0.1%" : Number(share.toFixed(1)) + "%"
  const metrics = [
    { label: "Source records", value: summary.record_count, icon: Files },
    { label: "Unmatched records", value: summary.unmatched_records, icon: Unlink },
    { label: "Duplicate exceptions", value: summary.duplicate_exceptions, icon: Copy },
    { label: "Pending reviews", value: summary.pending_reviews, icon: ClipboardList },
  ]
  return (
    <div>
      <PageHeading title="Overview" action={
        <Link href={`${hrefBase}/new`} className="inline-flex h-10 gap-2 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground">
          <Plus size={16} />New reconciliation
        </Link>
      } />
      <section aria-label="Financial summary" className="balances">
        <div className="balance-metric">
          <span className="balance-label">Authorized settlement</span>
          <strong>{formatBalance(summary.authorized_allocation_cents, summary.amounts_available, summary.currency)}</strong>
          <CalculationNote note={summary.aggregate_notes.authorized_allocation_cents} />
        </div>
        <div className="balance-metric">
          <span className="balance-label">Outstanding</span>
          <strong>{formatBalance(summary.outstanding_cents, summary.amounts_available, summary.currency)}</strong>
          {summary.outstanding_known === false ? <p className="balance-note">Confirmed outstanding excludes unconfirmed cases.</p> : null}
          <CalculationNote note={summary.aggregate_notes.outstanding_cents} />
        </div>
        <div className="balance-metric">
          <span className="balance-label">Discrepancies</span>
          <strong>{formatBalance(summary.discrepancy_cents, summary.amounts_available, summary.currency)}</strong>
          <p className="balance-note">
            {formatCount(summary.discrepancy_count)} {summary.discrepancy_count === 1 ? "decision" : "decisions"}
            {typeof summary.observed_shortfall_cents === "number" && summary.observed_shortfall_cents !== summary.discrepancy_cents
              ? `. Observed difference ${formatBalance(summary.observed_shortfall_cents, summary.amounts_available, summary.currency)}.`
              : null}
            {summary.observed_shortfall_unknown ? ` ${formatCount(summary.observed_shortfall_unknown)} observed differences unknown.` : null}
          </p>
          <CalculationNote note={summary.aggregate_notes.discrepancy_cents} />
        </div>
        <div className="balance-metric">
          <span className="balance-label">Unresolved exposure</span>
          <strong>{formatBalance(summary.unresolved_exposure_cents, summary.amounts_available, summary.currency)}</strong>
          <p className="balance-note">
            Not a confirmed loss
            {summary.unresolved_exposure_unknown ? `. ${formatCount(summary.unresolved_exposure_unknown)} cases unknown and excluded.` : "."}
            {summary.historical_open_reviews ? ` ${formatCount(summary.historical_open_reviews)} historical reviews remain open.` : null}
          </p>
          <CalculationNote note={summary.aggregate_notes.unresolved_exposure_cents} />
        </div>
        <Link href={`${hrefBase}/reviews`}>Review queue <ArrowUpRight size={16} /></Link>
      </section>
      <div className="metric-grid my-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon }, index) => (
          <Link key={label} href={hrefBase + (index === 3 ? "/reviews" : "/runs")} className="metric rounded-md bg-card border p-4">
            <ArrowUpRight className="metric-arrow" size={16} />
            <Icon size={35} className="metric-icon mb-3"/>
            <p className="text-3xl tracking-tight font-medium">{formatCount(value)}</p>
            <p className="text-sm text-muted-foreground">{label}</p>
          </Link>
        ))}
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card className="decision-card">
          <CardHeader><CardTitle>Decision breakdown</CardTitle></CardHeader>
          <CardContent className="decision-layout">
            <div className="decision-ring">
              <svg viewBox="0 0 120 96" fill="none" aria-hidden="true">
                {total === 0 && <path d="M14.2 88.62 A54 54 0 1 1 105.8 88.62" stroke="var(--border)" strokeWidth="8" strokeLinecap="round" />}
                {segments.map(({ index, share, path }) => share > 0 && (
                  <path key={index} d={path} stroke={outcomes[index].color} strokeWidth="8"
                    strokeLinecap="round" opacity={focus === null || focus === index ? 1 : 0.28} />
                ))}
              </svg>
              <div aria-live="polite">
                <strong>{formatCount(focus === null ? total : outcomes[focus].value)}</strong>
                {focus === null ? "Total" : percentage(shares[focus])}
              </div>
            </div>
            <div>
              {outcomes.map((part, index) => (
                <button type="button" key={part.label} aria-pressed={focus === index}
                  onClick={() => setFocus(focus === index ? null : index)}>
                  <i aria-hidden="true" style={{ background: part.value ? part.color : "var(--muted-foreground)" }} />
                  <span>{part.label}</span>
                  <b aria-hidden="true" />
                  <strong>{formatCount(part.value)}</strong>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex flex-wrap justify-between gap-2">Processing <StatusBadge tone="info">{modeLabel(summary.processing_mode)}</StatusBadge></CardTitle></CardHeader>
          <CardContent>
            {[
              ["Calls completed / reserved", `${formatCount(usage.completed)} / ${formatCount(usage.reserved)}`],
              ["Reported tokens in / out", usage.input_tokens || usage.output_tokens ? `${formatCount(usage.input_tokens)} / ${formatCount(usage.output_tokens)}` : "Unavailable"],
              ["Model cost", usage.cost_known ? "Known" : "Unavailable"],
              ["Recovery events", formatCount(summary.recovery_events)],
            ].map(([label, value]) => <div key={label} className="usage-row flex justify-between gap-2 py-1.5"><span className="text-muted-foreground">{label}</span>{value}</div>)}
          </CardContent>
        </Card>
      </div>
      <Card className="mt-4">
        <CardHeader>
          <CardTitle className="flex justify-between">Recent activity <Link className="text-sm" href={`${hrefBase}/audit`}>Audit logs ↗</Link></CardTitle>
        </CardHeader>
        <CardContent>
          {summary.recent_activity.length === 0 ? (
            <p className="text-sm text-muted-foreground">No audit events yet.</p>
          ) : (
            <ul className="activity-feed divide-y divide-border">
              {summary.recent_activity.map((item) => (
                <li key={item.id} className="flex flex-col gap-1 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
                  <span>{auditDescription(item.event_type)}</span>
                  <time dateTime={item.created_at ?? undefined}>{formatTimestamp(item.created_at)}</time>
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
    `summary-${workspace.workspaceId ?? "none"}`,
    () => getSummary(workspace.token ?? "", workspace.workspaceId ?? ""),
  )
  if (previewSummary) {
    return <OverviewBody summary={previewSummary} hrefBase={hrefBase} />
  }
  if (workspace.status === "empty") {
    return (
      <div>
        <PageHeading title="Overview" />
        <EmptyState title="No workspace yet" description="Create a workspace in Settings." action={<Link href="/app/settings" className="text-sm font-medium text-primary underline">Open settings</Link>} />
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
