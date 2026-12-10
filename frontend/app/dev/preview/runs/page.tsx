import { notFound } from "next/navigation"

import { RunsView } from "@/components/reconciliation/runs-view"
import { previewRun } from "@/lib/fixtures/preview-data"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <RunsView previewRuns={[previewRun]} />
}
