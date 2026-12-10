import { notFound } from "next/navigation"
import { Suspense } from "react"

import { RunDetailView } from "@/components/reconciliation/run-detail-view"

async function PreviewRun({ params }: { params: Promise<{ runId: string }> }) {
  if (process.env.NODE_ENV === "production") notFound()
  const { runId } = await params
  return <RunDetailView runId={runId} preview />
}

export default function Page({ params }: { params: Promise<{ runId: string }> }) {
  return (
    <Suspense fallback={<p className="text-sm">Loading reconciliation</p>}>
      <PreviewRun params={params} />
    </Suspense>
  )
}
