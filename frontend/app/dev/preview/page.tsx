import { notFound } from "next/navigation"

import { PreviewOverview } from "@/components/dashboard/preview-overview"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <PreviewOverview />
}
