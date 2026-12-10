import { notFound } from "next/navigation"

import { OverviewView } from "@/components/dashboard/overview-view"
import { previewSummary } from "@/lib/fixtures/preview-data"

export default function PreviewOverview() {
  if (process.env.NODE_ENV === "production") notFound()
  return <OverviewView previewSummary={previewSummary} />
}
