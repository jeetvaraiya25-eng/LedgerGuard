import { Suspense } from "react"

import { RunDetailView } from "@/components/reconciliation/run-detail-view"

async function RunLoader({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params
  return <RunDetailView runId={runId} />
}

export default function RunPage({ params }: { params: Promise<{ runId: string }> }) {
  return (
    <Suspense fallback={<p className="text-sm">Loading reconciliation</p>}>
      <RunLoader params={params} />
    </Suspense>
  )
}
